

## Project description
This is a data migration project. Source of the data is MySQL running on-prem. Target of the data is AWS Aurora PostgreSQL. The software systems suing this data on-prem will be migrated to the cloud and they will be running parallel for about 6 months. During this 6 months we need to run the data migration every week to ensure that data is copied from on-prem database to the cloud. So the data migration project need to be capable of doing incremental data migration. 

Keep this project simple but effective.

Please suggest 3 alternative architectures. Document them in ARCHITECTURE-OPTIONS.md

===

I like option 2. Lets remove Docker from it.

===

Write option 2 in ARCHITECTURE.md

===

Update README.md with high level description of the project.





## Read source db schema
Please download the SQLite darabase from:
https://github.com/lerocha/chinook-database/blob/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite

Read the db and generate schema documentation with some database statistics. 





## Analysis for SQL to NoSQL

Please study Chinook_Sqlite.sqlite the database and its schema. Schema is described in CHINOOK_DATABASE_SCHEMA.md file. 

We would like to convert this database into NoSQL schema that is suitable for AWS DynamoDB. 

When converting a relational database schema to NoSQL, the general guidance involves shifting from a highly normalized, storage-efficient model to one that is denormalized and optimized for the specific data access patterns of the application. 

Here are some general guidelines:

Prioritize application access patterns over data structure: NoSQL schema design starts with understanding how the application will query and use the data, rather than focusing purely on data relationships. Design the schema so that data accessed together is stored together to minimize the need for joins, which are often expensive or not supported in NoSQL.
Denormalize by embedding related data: Instead of storing related data in separate tables and joining them (as in RDBMS), embed child entities within their parent document where the relationship is "contained" or "one-to-few". For example, OrderDetails might be embedded within an Order document.
Use references for many-to-many or large, dynamic relationships: For relationships that are many-to-many, or one-to-many where the "many" side can grow very large, use references (e.g., storing an ID in one document that links to another collection) instead of embedding to avoid excessively large documents. This helps manage data growth and update efficiency.
Choose the right NoSQL database type: NoSQL is a broad category including key-value, document, column-family, and graph databases. The optimal schema depends heavily on the specific type chosen. Select the database that best fits your primary use case (e.g., document stores for flexible content, graph for highly interconnected data).
Plan for schema flexibility and evolution: Relational databases have rigid, predefined schemas. NoSQL databases generally offer dynamic, flexible schemas, allowing for easier evolution as application requirements change. Embrace this flexibility, but still design a thoughtful initial schema to ensure good performance, supporting both current and likely future data needs. 

===

Document these in MIGRATION-DESIGN.md

## Fix target to DynamoDB

Update ARCHITECTURE.md and ARCHITECTURE-OPTIONS.md to use DynamoDb as target database. Just change it. Do not record that we decided to change. 

## Create migration tool

Create a folder migration-tool. In that folder, create migration CLI tool that will support incremental migration. Read MIGRATION-DESIGN.md to understand schema migration. Read CHINOOK_DATABASE_SCHEMA.md to understand source schema. SQLite database file is Chinook_Sqlite.sqlite.

Create a file based simple control file that helps in incremental migration. Migration tool would migrate incremental data. You have to remember how much data was uploaded last time.

Assume that you are running on EC2 and have necessary roles to use AWS services. Default region is us-east-1. 

CLI should create target db if it does not exist. 

## Test migration tool

Run the migration tool. Generate the migration report.


## Migration tool report
Migration tool should generate a nice static HTML report that captures migration operation.

You can run the migration tool with reset force flag.


## Fix bugs
Is following command supposed to delete the DynamoDB tables?

Can this tool be used to delete the DynamoDB tables?


## Explain SQL to NoSQL 

This project is migrating data from SQLite to DynamoDb. Please create a document that explain the mapping of old schema to new NoSQL schema. Also explain the rationale behind new schema. You can use MIGRATION-DESIGN.md for some information. Also read the python code to get more information. 


## Reverse engineer prompt

Read this complete project and create a prompt for AI coding agent to create such and application. The prompt should contain all the requirements in detail. Do not add something that is not there in this project. Make sure you do not prescribe the solution. Only give requirements in the prompt, not the implementation. Do not provide any Python code hints. Do not describe tables. Ask AI Agent to analyze the database.

Mention in the prompt that the database file can be downloaded from: https://github.com/lerocha/chinook-database/blob/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite


===

I have created a GitHub project. Here is the repo URL: https://github.com/kashodiya/data-migration-demo-oh-1.

Please store this solution in the GitHub project.



## Commit

Commit and push to the repo without creating branch or the PR.

## Capture trajectory
Capture agent and user conversation summary in this chat and put it in trajectory-8.md file in /workspace folder.
