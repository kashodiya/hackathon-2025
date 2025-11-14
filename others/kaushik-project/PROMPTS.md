

##

Create a folder called docs and create a doc SOURCE-DB-INFO.md. IN that file document the scehma information about the Chinook db.



##

You are a database expoert who knows all the best practice of converting SQL relational schema to NoSQL. Read docs/SOURCE-DB-INFO.md to get info about Chinook_Sqlite.sqlite database. Design a schema for AWS DynamoDB to migrate date from SQLite db. Store design in docs/SCHEMA-MIGRATION-DESIGN.md file.

---

I do not like DynamoDB table design. You should use denormalized data from SQLite, not just one to one mapping. Please try again.



##

We need to migrate data from SQLite to AWS DynamoDB. Migration should be incremental if run again to resume from last and move newly added records. The state file of the migration run should be stored and read from S3 bucket: s3://aise-artifacts/kaushik. Use files in docs folder to get information about existing schema and target schema. Source db is Chinook_Sqlite.sqlite.

User should be able to start the migration from web app. Web app should report the details of the migration. 


##

Commit and push to the repo
