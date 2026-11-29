# trainr web

The Student's side of trainr: door note, camera check, the video consultation with the Patient (LiveKit), the
assessment note and the Report. It talks to the API in `../server`.

## Develop

```sh
npm install
npm run dev     # http://localhost:3000, calling the API on http://localhost:8000
```

`NEXT_PUBLIC_API_URL` points the app at another API. It is read at build time; an empty value means same origin. The API
must allow the app's origin (`WEB_ORIGIN`, default `http://localhost:3000`). The consultation needs Chrome, wired
headphones, and a LiveKit server with the patient agent. `NEXT_PUBLIC_ROOM_TONE=off` (build time) silences the quiet
room sound behind the Patient's voice (`src/lib/room-tone.ts`).

```sh
npm run lint && npx tsc --noEmit && npm test && npm run build
```

## Docker

```sh
docker build -t trainr-web .                                                  # same-origin API
docker build --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000 -t trainr-web .
docker run -p 3000:3000 trainr-web
```
