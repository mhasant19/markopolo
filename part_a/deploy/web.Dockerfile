# The web app, built from the folder part_a/web. Development stops at the first stage.

FROM node:24-alpine AS development

# The packages live here and not in the app folder, so mounting the source never hides them.
WORKDIR /opt/web
RUN corepack enable
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY index.html tsconfig.json vite.config.ts ./
COPY src ./src
EXPOSE 5173
CMD ["node_modules/.bin/vite", "--host=0.0.0.0", "--strictPort"]


FROM development AS build

RUN pnpm build


# Only the built files, and a server for them. The proxy adds HTTPS and the way to the API.
FROM caddy:2-alpine

COPY --from=build /opt/web/dist /srv
USER 65534:65534
EXPOSE 8080
CMD ["caddy", "file-server", "--root=/srv", "--listen=:8080"]
