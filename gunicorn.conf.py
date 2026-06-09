import multiprocessing

bind = "127.0.0.1:8000"
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "sync"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 50
timeout = 120
keepalive = 5

errorlog = "/var/log/gunicorn/shelterops-error.log"
accesslog = "/var/log/gunicorn/shelterops-access.log"
capture_output = True
enable_stdio_inheritance = True

daemon = False
