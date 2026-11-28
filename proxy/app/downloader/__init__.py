"""Media Downloader feature: public YouTube and Instagram downloads.

Mounted into the shared FastAPI app as the /dl/* router. It keeps its own SQLite
database (DL_DB_PATH) and its own download directory, separate from the art proxy.
"""
