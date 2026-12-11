FROM node:26-alpine AS build
RUN npm install --global pnpm@11.1.2
WORKDIR /app/web
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web ./
ARG VITE_SENTRY_DSN=
ARG SENTRY_RELEASE=
RUN VITE_SENTRY_DSN=$VITE_SENTRY_DSN SENTRY_RELEASE=$SENTRY_RELEASE pnpm build

FROM nginx:1.29-alpine
COPY --from=build /app/web/dist /usr/share/nginx/html
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
