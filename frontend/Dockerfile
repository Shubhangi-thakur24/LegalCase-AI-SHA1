# LegalCase AI — Frontend Containerfile
# Multi-stage production build with minimal alpine runtime

FROM node:20-alpine AS build

LABEL org.opencontainers.image.title="LegalCase AI Frontend"
LABEL org.opencontainers.image.description="Explainable Bilingual Multi-Agent Legal Intelligence Platform Web Client"
LABEL maintainer="LegalCase AI Team"

WORKDIR /app

# Build arguments for Vite environment variables
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_AUTH_PROVIDER=http
ARG VITE_FIREBASE_CONFIG=""
ARG VITE_FIREBASE_API_KEY=""
ARG VITE_FIREBASE_AUTH_DOMAIN=""
ARG VITE_FIREBASE_PROJECT_ID=""
ARG VITE_FIREBASE_STORAGE_BUCKET=""
ARG VITE_FIREBASE_MESSAGING_SENDER_ID=""
ARG VITE_FIREBASE_APP_ID=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_AUTH_PROVIDER=$VITE_AUTH_PROVIDER
ENV VITE_FIREBASE_CONFIG=$VITE_FIREBASE_CONFIG
ENV VITE_FIREBASE_API_KEY=$VITE_FIREBASE_API_KEY
ENV VITE_FIREBASE_AUTH_DOMAIN=$VITE_FIREBASE_AUTH_DOMAIN
ENV VITE_FIREBASE_PROJECT_ID=$VITE_FIREBASE_PROJECT_ID
ENV VITE_FIREBASE_STORAGE_BUCKET=$VITE_FIREBASE_STORAGE_BUCKET
ENV VITE_FIREBASE_MESSAGING_SENDER_ID=$VITE_FIREBASE_MESSAGING_SENDER_ID
ENV VITE_FIREBASE_APP_ID=$VITE_FIREBASE_APP_ID

# Cache package dependencies
COPY package.json package-lock.json ./
RUN npm ci

# Copy source and build static bundle
COPY . .
RUN npm run build

# Runtime Stage: High-performance Nginx Alpine
FROM nginx:stable-alpine3.24-slim AS runtime

# Copy custom Nginx configuration with SPA support and health probe
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled static assets from build stage
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

# Health check to ensure Nginx is responding
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://localhost:80/health"]

CMD ["nginx", "-g", "daemon off;"]
