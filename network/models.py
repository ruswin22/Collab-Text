from django.db import models

class NodeConfig(models.Model):
    # To store our own site_id
    site_id = models.CharField(max_length=100, unique=True)

class Peer(models.Model):
    url = models.URLField(unique=True) # e.g., http://127.0.0.1:8001
