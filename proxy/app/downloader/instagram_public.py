"""Public Instagram metadata fallback via yt-dlp's current logged-out extractor.
The returned iPhone media schema is converted to Instaloader's post schema so the
existing bounded download, carousel packaging and thumbnail behavior stay in place.
"""

def post_node(product):
    media_type = product.get("media_type")
    images = product.get("image_versions2", {}).get("candidates", [])
    image = max(images, key=lambda item: item.get("width", 0), default={})
    videos = product.get("video_versions") or []
    video = max(videos, key=lambda item: item.get("width", 0), default={})
    user = product.get("user") or {}
    caption = product.get("caption") or {}
    node = {
        "id": str(product.get("pk") or product.get("id", "")).split("_")[0],
        "shortcode": product.get("code", ""),
        "__typename": "GraphSidecar" if media_type == 8 else "GraphVideo" if media_type == 2 else "GraphImage",
        "is_video": media_type == 2,
        "display_url": image.get("url", ""),
        "dimensions": {"width": image.get("width", 0), "height": image.get("height", 0)},
        "owner": {"id": str(user.get("pk", "")), "username": user.get("username", ""), "is_private": False},
        "taken_at_timestamp": product.get("taken_at", 0),
        "edge_media_to_caption": {"edges": [{"node": {"text": caption.get("text", "")}}]},
        "edge_media_to_comment": {"count": product.get("comment_count", 0), "edges": []},
        "edge_media_preview_like": {"count": product.get("like_count", 0)},
        "location": None,
        "video_url": video.get("url", ""),
        "video_duration": product.get("video_duration", 0),
        "video_view_count": product.get("play_count", 0),
    }
    if media_type == 8:
        node["edge_sidecar_to_children"] = {"edges": [{"node": post_node(item)} for item in product.get("carousel_media", [])]}
    return node


def public_post(loader, shortcode, *, proxy=""):
    import instaloader
    import yt_dlp
    from yt_dlp.extractor.instagram import InstagramIE
    from yt_dlp.utils import ExtractorError

    class MetadataExtractor(InstagramIE):
        product = None
        def _extract_product(self, product_info, *args, **kwargs):
            self.product = product_info
            return super()._extract_product(product_info, *args, **kwargs)

    class QuietLogger:
        def debug(self, message): pass
        def warning(self, message): pass
        def error(self, message): pass

    options = {"quiet": True, "no_warnings": True, "skip_download": True,
               "socket_timeout": 20, "extractor_retries": 0, "retries": 0,
               "logger": QuietLogger()}
    if proxy:
        options["proxy"] = proxy
    with yt_dlp.YoutubeDL(options) as downloader:
        extractor = MetadataExtractor(downloader)
        try:
            extractor.extract("https://www.instagram.com/p/" + shortcode + "/")
        except ExtractorError:
            # Photo posts have valid metadata but no video formats in yt-dlp.
            if not extractor.product:
                raise
        if not isinstance(extractor.product, dict):
            raise ValueError("No public Instagram metadata")
        node = post_node(extractor.product)
        if not node["id"] or not node["display_url"]:
            raise ValueError("Incomplete public Instagram metadata")
        return instaloader.Post(loader.context, node)
