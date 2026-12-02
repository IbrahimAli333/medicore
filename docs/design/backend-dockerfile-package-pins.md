# Design note: safer Debian package pins in the backend Dockerfile

Status: proposal, not implemented.

## What the pins are for

`backend/Dockerfile` installs exact Debian versions on top of
`python:3.12-slim-trixie`:

```dockerfile
apt-get install --yes --no-install-recommends \
    libssl3t64=3.5.7-1~deb13u2 openssl=3.5.7-1~deb13u2 ... gzip=1.13-1+deb13u1
```

They exist for the container security scan. The Trivy gate (`make
container-security-audit`) fails on HIGH/CRITICAL findings that are not in
`.trivyignore`, and each pin is the Debian security release that clears a
scanned CVE (for example `CVE-2026-14456` in openssl, recorded in
[`deployment-release-checklist.md`](../runbooks/deployment-release-checklist.md)).
The pin makes that fix a build requirement instead of an accident of timing,
and `tests/static/test_backend_dockerfile_hardening.py` keeps it from being
dropped.

## Why exact pins are fragile

1. **Superseded versions disappear.** `security.debian.org` serves only the
   current version of each package in a suite. When Debian ships
   `3.5.7-1~deb13u3`, `openssl=3.5.7-1~deb13u2` stops resolving and every
   image build fails. That happens exactly when a new security fix lands,
   which is the worst time to lose the ability to rebuild.
2. **Newer base images conflict.** `FROM` uses a floating tag and `make
   container-security-image` builds with `--pull`. Once the base image ships a
   newer version, the pin becomes a downgrade and apt refuses it.
3. **They hold the image back.** An exact pin blocks the next security fix
   until someone edits the Dockerfile, even though the scan purpose only needs
   "at least this version".
4. **They do not make the build reproducible.** The base tag floats, so exact
   package pins give neither a stable image nor a stable scan.

## Proposal: version floors, a digest-pinned base, and scheduled rebuilds

1. **Floors instead of exact versions.** Keep the qualified versions in one
   file, `backend/container/package-floors.txt`:

   ```text
   # package            minimum version    reason
   openssl              3.5.7-1~deb13u2    CVE-2026-14456
   libssl3t64           3.5.7-1~deb13u2    CVE-2026-14456
   ```

   The Dockerfile installs or upgrades the named packages from trixie and
   trixie-security without a version, then checks each floor and fails the
   build if any installed version is lower:

   ```sh
   while read -r pkg floor _; do
     installed="$(dpkg-query -W -f='${Version}' "$pkg")"
     dpkg --compare-versions "$installed" ge "$floor" \
       || { echo "$pkg $installed < $floor"; exit 1; }
   done < package-floors.txt
   ```

   A superseded fix no longer breaks the build, a newer fix is picked up
   automatically, and the image can never contain a version below the one
   the scan qualified.

2. **Pin the base image by digest**
   (`python:3.12-slim-trixie@sha256:...`, the digest already recorded in the
   exception register). Let Dependabot or Renovate propose digest bumps as
   PRs, so every base change goes through the `container-security` CI job
   before merging.

3. **Keep the evidence where it belongs.** The CycloneDX SBOM from `make
   container-sbom` already records the exact installed versions of each
   release image. That is the audit record. The Trivy gate, `.trivyignore`
   and the exception register stay as they are.

4. **Scheduled rebuild and scan.** Add a weekly `schedule:` trigger to
   `release-evidence.yml`, so new Debian fixes and new CVEs show up without
   waiting for a code change.

5. **Tests.** Replace the exact-string assertions in
   `test_backend_dockerfile_hardening.py` with checks that the Dockerfile
   reads `package-floors.txt`, that every floor line names a package and a
   reason, and that no `pkg=version` pins remain. Add the floor check to the
   container job so a missing fix fails CI.

## Optional: bit-for-bit reproducible release builds

If auditors need to rebuild an old release exactly, build release images
against `snapshot.debian.org` at a fixed timestamp. Old versions stay
resolvable there, so exact pins would work. Snapshot mirrors are slower and
sometimes rate-limited, so use them only for release rebuilds, not every CI
run.

## Risks

- An unpinned upgrade can pull a Debian update with a regression. Debian
  stable security updates are narrow, and the CI tests and deployment smoke
  checks run against the built image, but nothing blocks the new version
  before those checks.
- The floors file can go stale. The weekly scan, and the rule that each floor
  names its CVE, make removing obsolete floors a routine review item.
