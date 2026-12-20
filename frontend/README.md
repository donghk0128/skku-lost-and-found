# Frontend

The SKKU Finder client uses Expo, React Native, and Expo Router. It provides login, lost/found post lists, manual and AI-assisted post creation, matching recommendations, chat and return confirmation, favorites, saved search conditions, and account management. It supports Korean and English with shared code for Android, iOS, and web.

[Project documentation](../README.md)

## Directory structure

```text
frontend/
├── assets/                    # Fonts, icons, images, and Expo icon source assets
├── plugins/                   # Expo config plugins for native build settings
├── scripts/                   # Project maintenance scripts
├── src/
│   ├── app/                   # Expo Router screens, routes, and layouts
│   │   ├── (tabs)/            # Home, chat, and account tab screens
│   │   ├── chat/[id].tsx      # One-to-one chat screen
│   │   └── post/[id].tsx      # Post detail screen
│   ├── components/            # Shared UI, forms, maps, chat, and post components
│   │   └── ui/                # Reusable low-level UI components
│   ├── constants/             # Shared theme constants
│   ├── hooks/                 # Theme and platform-aware React hooks
│   ├── i18n/                  # Locale provider and Korean/English strings
│   ├── lib/                   # API clients, storage, caching, maps, and push logic
│   └── providers/             # Authentication and notification state providers
├── tests/                     # Node-based frontend unit tests and test helpers
├── .env.example               # Public frontend environment-variable template
├── app.config.js              # Dynamic Expo, maps, Firebase, and plugin configuration
├── app.json                   # Expo application metadata
├── eas.json                   # EAS development, preview, and production profiles
├── index.js                   # Application entry point
├── metro.config.js            # Metro bundler and SVG configuration
├── package.json               # npm scripts and dependencies
└── tsconfig.json              # TypeScript configuration
```

Generated or machine-local directories such as `node_modules/`, `.expo/`, and `android/` are excluded from the tree and from Git.

## Screens and code structure

| Path or directory                                                                                              | Responsibility                                                               |
| -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| `src/app/(tabs)/`                                                                                              | Home post list, chat list, and account tabs                                  |
| `src/app/login.tsx`, `src/app/signup*.tsx`, `src/app/password-reset.tsx`                                       | Login, sign-up, email verification, and password reset                       |
| `src/app/create-post*.tsx`                                                                                     | Creation method selection, manual/AI-assisted drafting, and map selection    |
| `src/app/post/[id].tsx`, `src/app/chat/[id].tsx`                                                               | Post details, one-to-one chat, and return confirmation                       |
| `src/app/my-posts.tsx`, `src/app/favorites.tsx`, `src/app/keyword-conditions.tsx`, `src/app/notifications.tsx` | Own posts, favorites, saved search conditions, and notifications             |
| `src/app/profile-edit.tsx`, `src/app/password-change.tsx`, `src/app/withdrawal.tsx`                            | Profile, password, and account deletion                                      |
| `src/components/`                                                                                              | Shared post list, chat, map, and form UI                                     |
| `src/lib/`                                                                                                     | API clients, sessions, caching, local notifications, maps, and push handling |
| `src/providers/`                                                                                               | Authentication and local notification state                                  |
| `src/i18n/`                                                                                                    | Locale selection and Korean/English strings                                  |

`*.web.tsx` and `*.web.ts` files provide web-specific map, storage, and presentation behavior. `src/app/_layout.tsx` and nested `_layout.tsx` files define routes and screen layouts.

## API integration

`src/lib/*-api.ts` communicates with FastAPI, while `AuthProvider` manages authentication state. The base URL is `EXPO_PUBLIC_API_URL` in `.env.local`.

| Client area                                  | API                                                                      | Contract documentation                                                                             |
| -------------------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| Authentication and accounts                  | `/auth/*`, `/users/me/*`                                                 | [Authentication](../backend/app/auth/README.md), [accounts](../backend/app/users/README.md)        |
| Posts and photos                             | `/posts/*`, `/categories`                                                | [Posts](../backend/app/posts/README.md)                                                            |
| Candidate ranking and detail recommendations | `/posts/{post_id}/ranked-candidates`, `/posts/{post_id}/recommendations` | [Matching](../backend/app/matching/README.md)                                                      |
| Conversations and returns                    | `/chat/rooms/*`, WebSocket                                               | [Chat](../backend/app/chat/README.md)                                                              |
| AI drafts                                    | `/ai/*`                                                                  | [AI post drafts](../backend/app/ai/README.md)                                                      |
| Push and usage events                        | `/users/me/push-devices`, `/events`                                      | [Notifications](../backend/app/notifications/README.md), [events](../backend/app/events/README.md) |

The in-app local notification list and OS remote push delivery are managed separately. Remote push requires a mobile installation with permission granted and the device registered.

## Installation and execution

Copy the configuration file from the repository root, then run the remaining commands from `frontend/`. Supported Node versions are listed under [requirements](../README.md#requirements).

```powershell
Copy-Item frontend/.env.example frontend/.env.local
cd frontend
npm ci
npm run web
```

| Environment          | Example `EXPO_PUBLIC_API_URL`                           |
| -------------------- | ------------------------------------------------------- |
| Web or iOS simulator | `http://localhost:8000/api/v1`                          |
| Android emulator     | `http://10.0.2.2:8000/api/v1`                           |
| Physical phone       | A LAN or deployed API address reachable from the device |

Default backend Compose exposes only `127.0.0.1:8000` on the host. Using the local API from a phone requires separate host port and network configuration. Restart the development server after changing environment variables. `EXPO_PUBLIC_` values are bundled into the app and must not contain server secrets.

Mobile development uses a **development build** containing the Firebase native modules. Expo Go cannot run the app's full native feature set, including remote push. Local native builds require Android Studio or macOS with Xcode.

```powershell
npm run android
```

On macOS, use `npm run ios` to build for iOS. After installing the development app, use `npx expo start --dev-client` to connect to the development server. Official documentation: [Expo SDK 57](https://docs.expo.dev/versions/v57.0.0/), [development builds](https://docs.expo.dev/develop/development-builds/introduction/).

## Maps and push configuration

- Maps use `EXPO_PUBLIC_GOOGLE_MAPS_API_KEY` for native builds and `EXPO_PUBLIC_GOOGLE_MAPS_WEB_API_KEY` for web. Comments in [.env.example](./.env.example) describe how to obtain and configure each value.
- Firebase client configuration uses `google-services.json` on Android and `GoogleService-Info.plist` on iOS. Both platforms use the app identifier `com.skku.finder`.
- `GOOGLE_SERVICES_ANDROID` and `GOOGLE_SERVICES_IOS` override the configuration file paths. iOS push also requires Firebase APNs configuration, app signing, and entitlements.
- `app.config.js` configures map, Firebase, and notification plugins. The server Admin service-account file must not be included in the app.
- `eas.json` defines `development`, `preview`, and `production` profiles. Use the linked EAS project; `EAS_PROJECT_ID` and `EAS_PROJECT_OWNER` are optional overrides.
- Server delivery worker setup is described in the [notification README](../backend/app/notifications/README.md#server-setup-and-execution).

## Validation

Run from `frontend/`.

```powershell
npm run lint
npx tsc --noEmit
node --test tests/*.test.mjs
```

`npm run reset-project` replaces the current source with a starter template and is not part of normal development or execution.
