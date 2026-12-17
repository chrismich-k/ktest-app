# Stage 1: Build der React SPA
FROM node:26-alpine AS build
WORKDIR /app

# Abhängigkeiten kopieren und installieren
COPY package*.json ./
RUN npm ci

# Quellcode kopieren und SPA bauen
COPY . .
RUN npm run build

# Stage 2: Bereitstellung via Nginx
# nginx-unprivileged runs as user nginx (uid/gid 101), listens on 8080 and
# writes its pid and temp files to /tmp; it reads the files below as that
# user, so they stay owned by root
FROM nginxinc/nginx-unprivileged:alpine
COPY --from=build /app/dist /usr/share/nginx/html
# Custom Nginx-Konfiguration für den Router-Fix
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
