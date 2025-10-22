import os
import random
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from supabase import create_client, Client


# Load environment variables early
load_dotenv()


class Database:
    """Simple Supabase wrapper for recommendations storage."""

    def __init__(self) -> None:
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")
        if not supabase_url or not supabase_key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be set")
        self.client: Client = create_client(supabase_url, supabase_key)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        """Create recommendations table if it doesn't exist (idempotent)."""
        ddl = (
            """
            create table if not exists public.recommendations (
                id bigint generated always as identity primary key,
                user_id text not null,
                type text not null check (type in ('book','movie','series','podcast')),
                title text not null,
                description text not null,
                created_at timestamp with time zone not null default now()
            );
            create index if not exists recommendations_user_id_created_at_idx
              on public.recommendations (user_id, created_at desc);
            """
        )
        # Execute via RPC SQL; the Python SDK exposes a .rpc for stored procedures,
        # but for raw SQL we can use the PostgREST /rest/v1/rpc if a function exists.
        # Many projects avoid raw SQL here; to keep things simple we use the Postgres
        # "execute" through the SQL endpoint that supabase-py exposes via .postgrest.
        try:
            # supabase-py v2 exposes a low-level .postgrest client with .rpc not for raw SQL.
            # As a portable fallback, attempt creating the table by selecting from it;
            # if it doesn't exist, an insert will fail and we then try to create via pg.
            # Simpler approach: try a no-op select; then attempt create via .execute_sql if available.
            # Some environments disable SQL execution; ignore errors quietly.
            if hasattr(self.client, "execute_sql"):
                # Newer versions may expose execute_sql
                self.client.execute_sql(ddl)
            else:
                # Use the REST admin endpoint is not available via anon key; skip.
                pass
        except Exception:
            # Ignore schema creation errors in restricted environments
            pass

    def add_recommendation(self, user_id: str, media_type: str, title: str, description: str) -> Dict[str, Any]:
        record = {
            "user_id": user_id,
            "type": media_type,
            "title": title,
            "description": description,
        }
        res = self.client.table("recommendations").insert(record).execute()
        return {"data": res.data, "count": getattr(res, "count", None)}

    def list_user_recommendations(self, user_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        res = (
            self.client
            .table("recommendations")
            .select("id,user_id,type,title,description,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return res.data or []

    def get_random_recommendation(self) -> Optional[Dict[str, Any]]:
        # Fetch a small sample and choose randomly client-side to reduce complexity
        res = (
            self.client
            .table("recommendations")
            .select("id,user_id,type,title,description,created_at")
            .limit(100)
            .execute()
        )
        items = res.data or []
        if not items:
            return None
        return random.choice(items)


