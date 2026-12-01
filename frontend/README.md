# Pharmora frontend

This is the Flutter client. It includes Flutter Web support and PWA metadata for
installing Pharmora from a supported browser.

## Run locally

From this folder:

```bash
flutter pub get
flutter run -d chrome
```

## Build the installable web app

```bash
flutter build web --release --web-content-hash --no-web-resources-cdn
```

Publish the contents of `build/web/` over HTTPS. The service worker is enabled
for these content-hashed builds. It caches the app shell and static assets for
offline startup; API responses are deliberately not cached. Localhost can be
used for development. On iOS, users can install the site from Safari's Share
menu; browsers that support the install prompt show the in-app Install button.

The current Dart screen is Flutter's starter screen with Pharmora branding.
Customer storefront and pharmacy workspace screens can be added next.
