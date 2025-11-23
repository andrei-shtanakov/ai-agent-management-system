FROM nginx:alpine

# Copy static files
COPY src/web_ui/ /usr/share/nginx/html/

# Copy nginx config
COPY src/web_ui/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 3000

CMD ["nginx", "-g", "daemon off;"]
