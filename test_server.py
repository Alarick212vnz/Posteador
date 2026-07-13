#!/usr/bin/env python
import http.server
import socketserver
import json

PORT = 8501

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            html = """
<!DOCTYPE html>
<html>
<head><title>Posteador Test</title></head>
<body>
    <h1>✅ Servidor funcionando correctamente</h1>
    <p>Si ves este mensaje, el problema no es de conectividad.</p>
    <p>El puerto 8501 está accesible desde tu navegador.</p>
    <hr>
    <h2>Siguiente paso: Streamlit</h2>
    <p>Vamos a volver a intentar con Streamlit...</p>
</body>
</html>
            """
            self.wfile.write(html.encode())
        else:
            self.send_response(404)
            self.end_headers()

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Servidor de prueba en puerto {PORT}")
    print(f"Accede a: http://10.0.12.140:{PORT}")
    print(f"O: http://localhost:{PORT}")
    httpd.serve_forever()
