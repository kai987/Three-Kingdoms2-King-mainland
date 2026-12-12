// Local test server for already verified exports only.
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const base = path.resolve(process.argv[2]);
const types = {
  '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.css': 'text/css', '.wasm': 'application/wasm', '.json': 'application/json',
  '.png': 'image/png', '.woff2': 'font/woff2'
};
http.createServer((request, response) => {
  let relative = new URL(request.url, 'http://localhost').pathname;
  if (relative.endsWith('/')) relative += 'index.html';
  const file = path.resolve(base, '.' + relative);
  if (!file.startsWith(base + path.sep)) return response.writeHead(403).end();
  fs.stat(file, (error, stat) => {
    if (error || !stat.isFile()) return response.writeHead(404).end();
    response.writeHead(200, {
      'Content-Length': stat.size,
      'Content-Type': types[path.extname(file)] || 'application/octet-stream'
    });
    fs.createReadStream(file).on('error', () => response.destroy()).pipe(response);
  });
}).listen(Number(process.argv[3]), '127.0.0.1');
