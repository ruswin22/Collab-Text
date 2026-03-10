import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Peer
from core.document import get_document
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
import requests
import threading

@csrf_exempt
def add_peer(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            url = data.get('url')
            if url:
                peer, created = Peer.objects.get_or_create(url=url)
                return JsonResponse({'status': 'ok', 'created': created})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Invalid request'}, status=400)

def get_peers(request):
    peers = list(Peer.objects.values_list('url', flat=True))
    return JsonResponse({'peers': peers})

@csrf_exempt
def receive_sync(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            doc = get_document()
            
            # The payload can be a single operation or a list of ops
            ops = data.get('ops', [])
            
            channel_layer = get_channel_layer()
            applied_ops = []

            for op in ops:
                op_type = op.get('type')
                serialized_id = op.get('id')
                
                if op_type == 'insert':
                    char = op.get('char')
                    index = doc.remote_insert(char, serialized_id)
                    if index != -1:
                        applied_op = op.copy()
                        applied_op['index'] = index
                        applied_ops.append(applied_op)
                elif op_type == 'delete':
                    index = doc.remote_delete(serialized_id)
                    if index != -1:
                        applied_op = op.copy()
                        applied_op['index'] = index
                        applied_ops.append(applied_op)
            
            # Broadcast to local connected frontend clients via Channels
            if applied_ops and channel_layer:
                async_to_sync(channel_layer.group_send)(
                    "editor_sync",
                    {
                        "type": "sync_message",
                        "ops": applied_ops
                    }
                )

            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Invalid request'}, status=400)

def broadcast_ops_to_peers(ops):
    """
    Called by the websocket consumer when a local edit happens.
    Fires off async POST requests to all known peers.
    """
    peers = list(Peer.objects.values_list('url', flat=True))
    if not peers or not ops:
        return

    def send_to_peer(url):
        try:
            requests.post(f"{url}/network/receive_sync/", json={'ops': ops}, timeout=2)
        except Exception:
            pass # Ignore peer failures for now

    for peer in peers:
        threading.Thread(target=send_to_peer, args=(peer,)).start()
