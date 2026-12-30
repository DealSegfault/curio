import mcp_curio as m
with m.db() as c:c.execute("DELETE FROM traces WHERE source=? AND observation LIKE ?",("répétition test local","Test de déduplication isolé de validation %"))
