import os
import sys
import time

import jwt
from dotenv import load_dotenv

load_dotenv()
secret = os.environ["JWT_SECRET"]
role = sys.argv[1] if len(sys.argv) > 1 else "engineer"
print(jwt.encode({"sub": "dev-user", "role": role, "exp": int(time.time()) + 3600},
                 secret, algorithm="HS256"))
