# Public installer signing

This checklist does not publish artifacts or create credentials. Keep the existing v2.0.0
source tag unchanged. Tag the exact source commit used for signed binaries in a follow-up
release and record the signing fingerprints, file sizes, and SHA-256 checksums.

## Android

- The proposed stable identity is `app.frankesso.android`. Confirm it in Play Console
  before creating an app signing key or publishing. Keep the debug preview under its
  existing separate identity. Preview installs will not update into the public app.
- For a website APK and Google Play version that can update each other, use the same
  package and app signing key. Provide that owner-controlled key when setting up Play
  App Signing, and use a separate upload key for the Play app bundle. If the package
  is already enrolled, check its existing signing certificate before going further.
- CI builds the unsigned candidate with
  `gradle -p android -PfrankessoPublicCandidate=true :app:assembleRelease :app:lintRelease`.
  It checks the package, model, and permissions. CI retains the verified, unsigned APK and checksum for three days as a signing input, not a public release download.
- Sign the APK using the securely stored release key, verify the certificate fingerprint
  and signature with `apksigner verify --verbose --print-certs`, then install it on a
  physical ARM64 device and confirm chat works in airplane mode. Never put the key or
  its passwords in Git or in chat.

## Windows

- Use the single-download setup, which verifies the model during installation. It
  needs internet for that one download, not for chatting afterward. Document both
  the installer size and the separate model download size.
- Use a publicly trusted Authenticode signer, not a self-signed certificate. Verify the
  signature and timestamp on the final installer, then test installation, offline
  inference, and uninstallation from the signed release candidate.
- Keep the Bunhouse download buttons disabled until the signed release assets and
  their checksums have been verified.

References: [Android app signing](https://developer.android.com/studio/publish/app-signing)
and [Windows code signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options).
