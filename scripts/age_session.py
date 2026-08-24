import sys
from pymongo import MongoClient
from datetime import datetime, timezone, timedelta
db = MongoClient('mongodb://localhost:27017')['test_database']
old = (datetime.now(timezone.utc) - timedelta(seconds=300)).isoformat()
r = db.test_sessions.update_one({'id': sys.argv[1]}, {'$set': {'last_activity': old}})
print('matched', r.matched_count)
