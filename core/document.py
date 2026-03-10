import uuid
from .crdt import CRDTDocument

class DocumentManager:
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            # Generate a unique site ID for this server instance
            site_id = str(uuid.uuid4())[:8]
            cls._instance = CRDTDocument(site_id, initial_text="")
        return cls._instance

# Helper method to get the singleton
def get_document():
    return DocumentManager.get_instance()
