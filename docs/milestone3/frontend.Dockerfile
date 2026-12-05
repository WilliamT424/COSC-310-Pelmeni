FROM nginx:stable-alpine

COPY docs/milestone3/nginx.conf /etc/nginx/conf.d/default.conf
COPY frontend/ /usr/share/nginx/html/ui/

EXPOSE 80
