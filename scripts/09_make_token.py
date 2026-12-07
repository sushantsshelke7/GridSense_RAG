import os
import sys
import time

import jwt

secret = os.environ["JWT_SECRET"]
role = sys.argv[1] if len(sys.argv) > 1 else "engineer"
print(jwt.encode({"sub": "dev-user", "role": role, "exp": int(time.time()) + 3600},
                 secret, algorithm="HS256"))