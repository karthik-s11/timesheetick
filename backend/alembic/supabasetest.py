import sqlalchemy
from sqlalchemy import text

url = "postgresql://postgres.vjjbjyllpedhgtrzivdd:ZVgFoLjzTk8dL4rj@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres"
engine = sqlalchemy.create_engine(url)

tables_to_check = ['roles', 'users', 'user_roles']

try:
    with engine.connect() as conn:
        print("-" * 30)
        for table in tables_to_check:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
            count = result.scalar()
            print(f"Table '{table}' has {count} rows.")
        print("-" * 30)
except Exception as e:
    print(f"Error checking data: {e}")



