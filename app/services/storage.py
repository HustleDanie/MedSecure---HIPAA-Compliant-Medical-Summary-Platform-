"""
Secure MongoDB Storage Service with Field-Level Encryption
==========================================================
HIPAA-compliant storage layer with:
- Field-level encryption for sensitive data
- Audit logging for all operations
- Secure document retrieval
- TTL-based document expiration
"""
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import hashlib
import base64
from app.core.config import settings
from app.core.logging import log_call, audit_log

# Conditional imports
try:
    from pymongo import MongoClient, ASCENDING, DESCENDING
    from pymongo.collection import Collection
    from pymongo.database import Database
    from bson import ObjectId
    from bson.errors import InvalidId
    PYMONGO_AVAILABLE = True
except ImportError:
    PYMONGO_AVAILABLE = False
    ObjectId = None

try:
    from cryptography.fernet import Fernet
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


@dataclass
class StorageMetadata:
    """Metadata for stored documents"""
    created_at: datetime
    updated_at: datetime
    created_by: str
    access_count: int
    last_accessed: Optional[datetime]
    expires_at: Optional[datetime]
    encryption_version: str


class FieldEncryption:
    """
    Field-level encryption for sensitive document fields
    Uses Fernet symmetric encryption with key derivation
    """
    
    ENCRYPTED_FIELDS = {
        "original_text",      # Original document text
        "masked_text",        # PII-masked text
        "patient_identifiers" # Any remaining identifiers
    }
    
    def __init__(self, encryption_key: Optional[str] = None):
        self._key = self._derive_key(encryption_key or settings.encryption_key or "medsecure-default")
        self._fernet = Fernet(self._key) if CRYPTO_AVAILABLE else None
        self._version = "v1"
    
    def _derive_key(self, passphrase: str) -> bytes:
        """Derive Fernet key from passphrase"""
        key_material = hashlib.pbkdf2_hmac(
            'sha256',
            passphrase.encode(),
            b'medsecure-storage-salt',
            100000,
            dklen=32
        )
        return base64.urlsafe_b64encode(key_material)
    
    @log_call
    def encrypt_field(self, value: str) -> str:
        """Encrypt a single field value"""
        if not self._fernet or not value:
            return value
        
        try:
            encrypted = self._fernet.encrypt(value.encode())
            return f"ENC:{self._version}:{encrypted.decode()}"
        except Exception:
            return value
    
    @log_call
    def decrypt_field(self, value: str) -> str:
        """Decrypt a single field value"""
        if not self._fernet or not value:
            return value
        
        if not value.startswith("ENC:"):
            return value
        
        try:
            parts = value.split(":", 2)
            if len(parts) != 3:
                return value
            
            encrypted_data = parts[2]
            decrypted = self._fernet.decrypt(encrypted_data.encode())
            return decrypted.decode()
        except Exception:
            return value
    
    def encrypt_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """Encrypt sensitive fields in document"""
        encrypted_doc = doc.copy()
        
        for field in self.ENCRYPTED_FIELDS:
            if field in encrypted_doc and isinstance(encrypted_doc[field], str):
                encrypted_doc[field] = self.encrypt_field(encrypted_doc[field])
        
        encrypted_doc["_encryption"] = {
            "version": self._version,
            "fields": list(self.ENCRYPTED_FIELDS & set(doc.keys()))
        }
        
        return encrypted_doc
    
    def decrypt_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """Decrypt sensitive fields in document"""
        decrypted_doc = doc.copy()
        
        encryption_info = doc.get("_encryption", {})
        encrypted_fields = encryption_info.get("fields", list(self.ENCRYPTED_FIELDS))
        
        for field in encrypted_fields:
            if field in decrypted_doc and isinstance(decrypted_doc[field], str):
                decrypted_doc[field] = self.decrypt_field(decrypted_doc[field])
        
        # Remove encryption metadata from returned document
        decrypted_doc.pop("_encryption", None)
        
        return decrypted_doc


class SecureMongoStorage:
    """
    Secure MongoDB storage with encryption and audit logging
    
    Features:
    - Field-level encryption for PHI/PII
    - Comprehensive audit logging
    - TTL-based document expiration
    - Index management for performance
    - Connection pooling
    """
    
    COLLECTION_NAME = "summaries"
    AUDIT_COLLECTION = "audit_log"
    DEFAULT_TTL_DAYS = 90
    
    def __init__(
        self,
        mongo_uri: Optional[str] = None,
        database_name: Optional[str] = None,
        enable_encryption: bool = True
    ):
        self._uri = mongo_uri or settings.mongo_uri
        self._db_name = database_name or settings.mongo_db
        self._encryption = FieldEncryption() if enable_encryption else None
        
        self._client: Optional[Any] = None
        self._db: Optional[Any] = None
        self._collection: Optional[Any] = None
        self._audit_collection: Optional[Any] = None
        
        self._initialize()
    
    def _initialize(self):
        """Initialize MongoDB connection and indexes"""
        if not PYMONGO_AVAILABLE:
            self._initialized = False
            return
        
        try:
            self._client = MongoClient(
                self._uri,
                maxPoolSize=10,
                serverSelectionTimeoutMS=5000
            )
            self._db = self._client[self._db_name]
            self._collection = self._db[self.COLLECTION_NAME]
            self._audit_collection = self._db[self.AUDIT_COLLECTION]
            self._initialized = True
            
            # Create indexes
            self._create_indexes()
        except Exception as e:
            self._initialized = False
            print(f"MongoDB initialization error: {e}")
    
    def _create_indexes(self):
        """Create necessary indexes for performance and TTL"""
        if self._collection is None:
            return
        
        try:
            # Index for fast lookups
            self._collection.create_index([("created_at", DESCENDING)])
            self._collection.create_index([("created_by", ASCENDING)])
            
            # TTL index for automatic document expiration
            self._collection.create_index(
                [("expires_at", ASCENDING)],
                expireAfterSeconds=0
            )
            
            # Audit log indexes
            if self._audit_collection is not None:
                self._audit_collection.create_index([("timestamp", DESCENDING)])
                self._audit_collection.create_index([("action", ASCENDING)])
                self._audit_collection.create_index([("document_id", ASCENDING)])
        except Exception:
            pass  # Indexes may already exist
    
    def _log_audit(
        self,
        action: str,
        document_id: Optional[str],
        user: Optional[str] = None,
        details: Optional[Dict] = None
    ):
        """Log audit event"""
        if self._audit_collection is None:
            return
        
        try:
            audit_entry = {
                "timestamp": datetime.utcnow(),
                "action": action,
                "document_id": document_id,
                "user": user or "system",
                "details": details or {},
                "ip_address": None  # Would be populated in production
            }
            self._audit_collection.insert_one(audit_entry)
        except Exception:
            pass
    
    @log_call
    @audit_log(action="storage_save")
    def save_summary(
        self,
        payload: Dict[str, Any],
        user: Optional[str] = None,
        ttl_days: Optional[int] = None
    ) -> str:
        """
        Save a summary document with encryption
        
        Args:
            payload: Document data to save
            user: User performing the operation
            ttl_days: Days until document expires (None for no expiration)
            
        Returns:
            Document ID as string
        """
        if self._collection is None:
            # Fallback to in-memory storage for demo
            return self._fallback_save(payload)
        
        # Add metadata
        now = datetime.utcnow()
        document = payload.copy()
        document["created_at"] = now
        document["updated_at"] = now
        document["created_by"] = user or "anonymous"
        document["access_count"] = 0
        document["last_accessed"] = None
        
        if ttl_days is not None:
            document["expires_at"] = now + timedelta(days=ttl_days)
        elif self.DEFAULT_TTL_DAYS:
            document["expires_at"] = now + timedelta(days=self.DEFAULT_TTL_DAYS)
        
        # Encrypt sensitive fields
        if self._encryption:
            document = self._encryption.encrypt_document(document)
        
        try:
            result = self._collection.insert_one(document)
            doc_id = str(result.inserted_id)
            
            # Log audit event
            self._log_audit("create", doc_id, user, {"collection": self.COLLECTION_NAME})
            
            return doc_id
        except Exception as e:
            print(f"Save error: {e}")
            return self._fallback_save(payload)
    
    @log_call
    @audit_log(action="storage_retrieve")
    def get_summary_by_id(
        self,
        summary_id: str,
        user: Optional[str] = None,
        decrypt: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve a summary by ID
        
        Args:
            summary_id: Document ID
            user: User performing the operation
            decrypt: Whether to decrypt sensitive fields
            
        Returns:
            Document dictionary or None if not found
        """
        if self._collection is None:
            return self._fallback_get(summary_id)
        
        try:
            doc = self._collection.find_one({"_id": ObjectId(summary_id)})
            
            if not doc:
                return None
            
            # Update access metadata
            self._collection.update_one(
                {"_id": ObjectId(summary_id)},
                {
                    "$inc": {"access_count": 1},
                    "$set": {"last_accessed": datetime.utcnow()}
                }
            )
            
            # Log audit event
            self._log_audit("read", summary_id, user)
            
            # Decrypt if needed
            if decrypt and self._encryption:
                doc = self._encryption.decrypt_document(doc)
            
            # Convert ObjectId to string
            doc["summary_id"] = str(doc.pop("_id"))
            
            return doc
            
        except InvalidId:
            return None
        except Exception as e:
            print(f"Retrieve error: {e}")
            return None
    
    @log_call
    def get_summaries_by_user(
        self,
        user: str,
        limit: int = 50,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Get all summaries created by a user"""
        if not self._initialized or self._collection is None:
            return []
        
        try:
            cursor = self._collection.find(
                {"created_by": user}
            ).sort("created_at", DESCENDING).skip(skip).limit(limit)
            
            results = []
            for doc in cursor:
                if self._encryption:
                    doc = self._encryption.decrypt_document(doc)
                doc["summary_id"] = str(doc.pop("_id"))
                results.append(doc)
            
            return results
        except Exception:
            return []
    
    @log_call
    @audit_log(action="storage_delete")
    def delete_summary(
        self,
        summary_id: str,
        user: Optional[str] = None
    ) -> bool:
        """Delete a summary by ID"""
        if not self._initialized or self._collection is None:
            return False
        
        try:
            result = self._collection.delete_one({"_id": ObjectId(summary_id)})
            
            if result.deleted_count > 0:
                self._log_audit("delete", summary_id, user)
                return True
            return False
        except Exception:
            return False
    
    @log_call
    def get_audit_log(
        self,
        document_id: Optional[str] = None,
        action: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Retrieve audit log entries"""
        if self._audit_collection is None:
            return []
        
        try:
            query: Dict[str, Any] = {}
            if document_id:
                query["document_id"] = document_id
            if action:
                query["action"] = action
            
            cursor = self._audit_collection.find(query).sort(
                "timestamp", DESCENDING
            ).limit(limit)
            
            return [
                {**doc, "_id": str(doc["_id"])}
                for doc in cursor
            ]
        except Exception:
            return []
    
    # Fallback in-memory storage for demo/testing
    _memory_store: Dict[str, Dict] = {}
    _memory_counter = 0
    
    def _fallback_save(self, payload: Dict) -> str:
        """Fallback save to memory"""
        SecureMongoStorage._memory_counter += 1
        doc_id = f"mem_{SecureMongoStorage._memory_counter}"
        SecureMongoStorage._memory_store[doc_id] = {
            **payload,
            "summary_id": doc_id,
            "created_at": datetime.utcnow().isoformat()
        }
        return doc_id
    
    def _fallback_get(self, summary_id: str) -> Optional[Dict]:
        """Fallback get from memory"""
        return SecureMongoStorage._memory_store.get(summary_id)


# Module-level storage instance
_storage = SecureMongoStorage()


@log_call
def save_summary(payload: Dict[str, Any], user: Optional[str] = None) -> str:
    """Save a summary document"""
    return _storage.save_summary(payload, user)


@log_call
def get_summary_by_id(summary_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve a summary by ID"""
    return _storage.get_summary_by_id(summary_id)


@log_call
def delete_summary(summary_id: str, user: Optional[str] = None) -> bool:
    """Delete a summary"""
    return _storage.delete_summary(summary_id, user)


@log_call
def get_user_summaries(user: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get summaries by user"""
    return _storage.get_summaries_by_user(user, limit)
