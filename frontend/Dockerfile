# 前端一键启动：构建 React 产物并以 Nginx 托管（base=/takeaway/），同时反代 /api、/health。
# 可选高德 Key：docker compose build --build-arg VITE_AMAP_KEY=xxx frontend
FROM node:22-alpine AS build
WORKDIR /app
ARG VITE_AMAP_KEY=""
ARG VITE_AMAP_SECURITY_CODE=""
ENV VITE_AMAP_KEY=${VITE_AMAP_KEY}
ENV VITE_AMAP_SECURITY_CODE=${VITE_AMAP_SECURITY_CODE}
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx-frontend.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
