

python migrate.py init --source ../Chinook_Sqlite.sqlite --region us-east-1
# Force migration (this will delete and recreate all tables)
python migrate.py migrate --force
