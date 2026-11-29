# ==============================================================================
# Tier 2: Ingress & Routing Layer - NGINX Gateway Dockerfile
# ==============================================================================

FROM nginx:alpine

# Remove default configuration and install custom reverse proxy config
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]

