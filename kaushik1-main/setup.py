from setuptools import setup, find_packages

setup(
    name="sqlite-to-dynamodb-migrator",
    version="1.0.0",
    description="A comprehensive CLI tool for migrating data from SQLite to AWS DynamoDB",
    author="Data Migration Tool",
    packages=find_packages(),
    install_requires=[
        "boto3>=1.26.0",
        "click>=8.0.0",
        "colorama>=0.4.4",
        "tabulate>=0.9.0",
    ],
    entry_points={
        "console_scripts": [
            "migrate-db=migrator.cli.main:main",
        ],
    },
    python_requires=">=3.7",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.7",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
)
