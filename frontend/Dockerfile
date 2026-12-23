# 第一阶段：编译构建 Vue 3 SPA 应用
FROM node:20-alpine AS builder

ARG NPM_REGISTRY=""
ARG VITE_ADMIN_BASE_URL=""
ARG VITE_APP_VERSION=""
ENV VITE_ADMIN_BASE_URL=$VITE_ADMIN_BASE_URL
ENV VITE_APP_VERSION=$VITE_APP_VERSION

WORKDIR /app

# 复制包清单（以及可选的镜像源配置）
COPY package.json package-lock.json* .npmrc* ./

# 安装依赖（如需使用镜像源，可通过 --build-arg NPM_REGISTRY=... 指定）
RUN if [ -n "$NPM_REGISTRY" ]; then \
      npm ci --registry="$NPM_REGISTRY" || npm install --registry="$NPM_REGISTRY"; \
    else \
      npm ci || npm install; \
    fi

# 复制前端全部源代码
COPY . .

# 编译打包静态文件
RUN npm run build

# 第二阶段：轻量 Nginx 静态托管与反向代理
FROM nginx:alpine

# 复制构建产物到 Nginx 托管目录
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制 Nginx 代理配置文件
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
