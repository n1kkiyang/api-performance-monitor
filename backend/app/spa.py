"""Serve the built React app, including its "deep links".

React Router decides which page to show from the URL (e.g. /monitors/5)
inside the browser. But when you refresh /monitors/5 or open it from a
bookmark, the browser asks the SERVER for /monitors/5, and there's no
such file. So for any unknown path, we send back index.html and let
React Router show the right page.
"""

from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles


class SPAStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            # Real missing files (e.g. /assets/old.js) stay 404, so
            # broken links to files are still noticed. Only "page" paths
            # (no file extension) fall back to the app.
            if exc.status_code == 404 and "." not in path.rsplit("/", 1)[-1]:
                return await super().get_response("index.html", scope)
            raise
