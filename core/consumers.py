import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async

class EditorConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_group_name = 'editor_sync'
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        
        # We need to get document text synchronously since it's an in-memory object
        from .document import get_document
        doc = await sync_to_async(get_document)()
        
        await self.send(text_data=json.dumps({
            'type': 'init',
            'content': doc.get_text()
        }))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        from .document import get_document
        from network.views import broadcast_ops_to_peers
        doc = await sync_to_async(get_document)()
        ops = []

        try:
            if data['type'] == 'local_insert':
                ops = await sync_to_async(doc.local_insert)(data['char'], data['index'])
            elif data['type'] == 'local_delete':
                ops = await sync_to_async(doc.local_delete)(data['index'], data['length'])
        except Exception as e:
            # Send current doc state back to resync the client
            text = await sync_to_async(doc.get_text)()
            await self.send(text_data=json.dumps({
                'type': 'resync',
                'content': text
            }))
            return

        if ops:
            import threading
            threading.Thread(target=broadcast_ops_to_peers, args=(ops,)).start()

    async def sync_message(self, event):
        ops = event['ops']
        await self.send(text_data=json.dumps({
            'type': 'remote_ops',
            'ops': ops
        }))
