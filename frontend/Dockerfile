FROM node:24
WORKDIR /app

# Install ca-certificates tool
RUN apt-get update && apt-get install -y ca-certificates && rm -rf /var/lib/apt/lists/*

# Trust mkcert root CA
COPY /certs/rootCA.pem /usr/local/share/ca-certificates/mkcert-rootCA.crt
RUN update-ca-certificates

RUN npm install -g npm@latest
COPY frontend/package*.json ./
RUN npm install 


COPY frontend/ .
EXPOSE 5173

CMD ["npm","run","dev:docker"]
