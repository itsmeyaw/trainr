# trainr web: the Next.js standalone server on :3000.
FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Inlined into the browser bundle at build time. Empty = same origin (the API behind the same Caddy).
ARG NEXT_PUBLIC_API_URL=""
ARG NEXT_PUBLIC_PATIENT_FIGURE=""
ARG NEXT_PUBLIC_MIC_ECHO_CANCEL=""
ENV NEXT_TELEMETRY_DISABLED=1
RUN NEXT_PUBLIC_API_URL="$NEXT_PUBLIC_API_URL" npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
