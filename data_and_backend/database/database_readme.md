# Database Configuration and Data Loading

This directory contains the necessary files to set up the PostgreSQL database hosted on Render and load the processed clinical features CSV.

## 1. Render Database Setup in PyCharm

Our project uses a free-tier PostgreSQL instance hosted on Render. To connect to this database locally for development, use the PyCharm Database Tool.

### PyCharm Configuration Steps:

1. Open the Database tool window in PyCharm and add a new PostgreSQL Data Source.

2. Host/URL: You must use the **External Database URL** provided in the Render dashboard (e.g., dpg-xxx.oregon-postgres.render.com). Do not use the internal hostname.

3. Enter the corresponding Port (5432), Username, Password, and Database name.

4. SSL Configuration: Navigate to the Advanced or SSH/SSL tab and set the mode to `require`. The connection will fail without this step.

### Important Note on Render Free Tier:

The free tier of Render PostgreSQL is temporary and will automatically expire and be deleted **30 days** after creation. If the project timeline extends beyond this 30-day window, a new database instance must be created on Render, and the connection string in `load_data.py` and PyCharm must be updated accordingly.

## 2. Execution Workflow

You only need to run this pipeline **once**. Once the data is loaded, it persists in the cloud database and is ready for the frontend and machine learning models to consume.

### Step 1: Run schema.sql

Open `schema.sql` in PyCharm and execute the script against the connected Render database. This will drop any existing table and create a fresh `diabetic_encounters` table with the correct column data types.

### Step 2: Run load_data.py

After the schema is created, open your terminal and run the data loading script:

```bash
pip install pandas sqlalchemy psycopg2-binary
python load_data.py
```

This script will read the processed CSV data, convert column names to lowercase to comply with PostgreSQL standards, and insert the rows into the database.
