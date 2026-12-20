# 第一阶段：安装依赖并构建前端
FROM node:24-alpine AS builder

WORKDIR /app

# 优先复制依赖清单，利用 Docker 构建缓存
COPY frontend/package.json frontend/package-lock.json ./

# 根据锁文件安装依赖
RUN npm ci

# 复制前端项目文件
COPY frontend/ ./

# 本地 Docker 部署使用网站根路径
ENV VITE_BASE=/

# 编译 React 前端
RUN npm run build


# 第二阶段：使用 Nginx 运行前端
FROM nginx:alpine

# 使用项目已有的 Nginx 配置
COPY deploy/nginx.conf.example /etc/nginx/conf.d/default.conf

# 将构建完成的静态文件复制到 Nginx
COPY --from=builder /app/dist /usr/share/nginx/html

# 容器内部监听端口
EXPOSE 80

# 启动 Nginx
CMD ["nginx", "-g", "daemon off;"]