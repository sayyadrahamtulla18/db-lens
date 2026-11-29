# ==============================================================================
# Tier 1: Presentation Layer - Angular Client Dockerfile
# ==============================================================================

# Stage 1: Build Angular SPA
FROM node:20-alpine AS build
WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . ./
RUN npm run build -- --configuration production

# Stage 2: Serve via NGINX
FROM nginx:alpine
COPY --from=build /app/dist/db-lens/browser /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]

