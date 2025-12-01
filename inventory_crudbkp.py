from inventory_crudbkp import InventoryCRUD

DB_PATH = "inventory.db"

import sqlite3
import os
os.chdir('.')

conn = sqlite3.connect("inventory.db")
cur = conn.cursor()
cur.execute("PRAGMA foreign_keys = ON;")



conn = sqlite3.connect("inventory.db")
cur = conn.cursor()
cur.execute("PRAGMA foreign_keys = ON;")


def add_new_product_purchase(store_id, product_id, product_name, size,
                             vendor_number, vendor_name,
                             invoice_date, purchase_price, quantity):
    """
    Adds a new product purchase transaction to the database.
    Creates Product, Vendor, Invoice, and InvoiceLine if needed.
    ❗ Throws an error if ProductId already exists.
    Then prints the inserted row from all joined tables.
    """
    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    # 1️⃣ Check if ProductId already exists
    cur.execute("SELECT COUNT(*) FROM Products WHERE ProductId = ?;", (product_id,))
    product_exists = cur.fetchone()[0]

    if product_exists > 0:
        raise ValueError(f"❌ ProductId {product_id} already exists. Please use a new ProductId.")

    # 2️⃣ Ensure Vendor exists (insert if not)
    cur.execute("""
        INSERT OR IGNORE INTO Vendors (VendorNumber, VendorName)
        VALUES (?, ?)
    """, (vendor_number, vendor_name))

    # 3️⃣ Insert new Product
    cur.execute("""
        INSERT INTO Products (ProductId, Brand, ProductName, Size)
        VALUES (?, ?, ?, ?)
    """, (product_id, vendor_number, product_name, size))

    # 4️⃣ Create a new Invoice (header)
    cur.execute("""
        INSERT INTO Invoices (StoreId, VendorNumber, InvoiceDate)
        VALUES (?, ?, ?)
    """, (store_id, vendor_number, invoice_date))
    invoice_id = cur.lastrowid

    # 5️⃣ Add Invoice Line (detail)
    line_total = float(purchase_price) * float(quantity)
    inventory_id = f"INV_{invoice_id}_{product_id}"  # Unique inventory reference

    cur.execute("""
        INSERT INTO InvoiceLines (
            InvoiceId, ProductId,
            PurchasePrice, Quantity, LineTotal
        )
        VALUES (?, ?, ?, ?, ?)
    """, (invoice_id, product_id, float(purchase_price), quantity, line_total))

    conn.commit()
    print(f"✅ New product '{product_name}' added successfully under invoice {invoice_id}.")

    # ✅ Print the newly added row with full joined details
    print("\n📦 NEWLY ADDED PRODUCT PURCHASE (Joined View)")
    print("=" * 110)

    cur.execute("""
        SELECT 
            c.CityName,
            s.StoreId,
            v.VendorName,
            p.ProductName,
            p.Size,
            i.InvoiceDate,
            ROUND(il.PurchasePrice, 2) AS PurchasePrice,
            il.Quantity,
            ROUND(il.LineTotal, 2) AS LineTotal
        FROM InvoiceLines il
        JOIN Invoices i ON il.InvoiceId = i.InvoiceId
        JOIN Vendors v ON i.VendorNumber = v.VendorNumber
        JOIN Products p ON il.ProductId = p.ProductId
        JOIN Stores s ON i.StoreId = s.StoreId
        JOIN Cities c ON s.CityId = c.CityId
        WHERE il.InvoiceId = ? AND il.ProductId = ?;
    """, (invoice_id, product_id))

    rows = cur.fetchall()
    if not rows:
        print("(no matching row found)")
    else:
        col_names = [desc[0] for desc in cur.description]
        print(" | ".join(col_names))
        print("-" * 110)
        for row in rows:
            formatted = tuple(round(x, 2) if isinstance(x, float) else x for x in row)
            print(formatted)
    conn.close()





def update_existing_purchase(city, store_id, vendor_name, product_name, size, invoice_date, quantity):
    """
    Updates purchase quantity only if City, Store, and Product already exist.
    Uses the exact PurchasePrice from an existing record with the same ProductName.
    Prints only the updated row, formatted with decimal precision.
    """

    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    # 1️⃣ Verify City
    cur.execute("SELECT CityId FROM Cities WHERE CityName = ?;", (city,))
    city_row = cur.fetchone()
    if not city_row:
        print(f"❌ City '{city}' does not exist. Aborting update.")
        conn.close()
        return
    city_id = city_row[0]

    # 2️⃣ Verify Store
    cur.execute("SELECT CityId FROM Stores WHERE StoreId = ?;", (store_id,))
    store_row = cur.fetchone()
    if not store_row:
        print(f"❌ Store '{store_id}' does not exist. Aborting update.")
        conn.close()
        return
    if store_row[0] != city_id:
        print(f"❌ Store {store_id} is not located in '{city}'. Aborting update.")
        conn.close()
        return

    # 3️⃣ Verify Product
    cur.execute("SELECT ProductId, Brand FROM Products WHERE ProductName = ? AND Size = ?;", (product_name, size))
    product_row = cur.fetchone()
    if not product_row:
        print(f"❌ Product '{product_name}' ({size}) does not exist. Aborting update.")
        conn.close()
        return
    product_id, brand = product_row

    # 4️⃣ Ensure Vendor exists
    cur.execute("SELECT VendorNumber FROM Vendors WHERE VendorName = ?;", (vendor_name,))
    vendor_row = cur.fetchone()
    if vendor_row:
        vendor_number = vendor_row[0]
    else:
        cur.execute("INSERT INTO Vendors (VendorName) VALUES (?);", (vendor_name,))
        vendor_number = cur.lastrowid
        print(f"🤝 New vendor '{vendor_name}' added.")

    # 5️⃣ Check Invoice existence
    cur.execute("""
        SELECT InvoiceId FROM Invoices
        WHERE StoreId = ? AND VendorNumber = ? AND InvoiceDate = ?;
    """, (store_id, vendor_number, invoice_date))
    invoice_row = cur.fetchone()
    if invoice_row:
        invoice_id = invoice_row[0]
    else:
        cur.execute("""
            INSERT INTO Invoices (StoreId, VendorNumber, InvoiceDate)
            VALUES (?, ?, ?);
        """, (store_id, vendor_number, invoice_date))
        invoice_id = cur.lastrowid
        print(f"🧾 New invoice created (InvoiceId = {invoice_id}).")

    # 6️⃣ Get the latest PurchasePrice for this product (float-safe)
    cur.execute("""
        SELECT CAST(PurchasePrice AS REAL)
        FROM InvoiceLines il
        JOIN Products p ON il.ProductId = p.ProductId
        WHERE p.ProductName = ?
        ORDER BY il.InvoiceLineId DESC
        LIMIT 1;
    """, (product_name,))
    price_row = cur.fetchone()
    if not price_row:
        print(f"❌ No existing price found for '{product_name}'. Aborting update.")
        conn.close()
        return
    purchase_price = float(price_row[0])  # ensure float precision

    # 7️⃣ Update or Insert InvoiceLine
    cur.execute("""
        SELECT InvoiceLineId, Quantity 
        FROM InvoiceLines
        WHERE InvoiceId = ? AND ProductId = ?;
    """, (invoice_id, product_id))
    line_row = cur.fetchone()

    if line_row:
        line_id, old_qty = line_row
        new_qty = old_qty + quantity
        new_total = float(new_qty) * float(purchase_price)
        cur.execute("""
            UPDATE InvoiceLines
            SET Quantity = ?, PurchasePrice = ?, LineTotal = ?
            WHERE InvoiceLineId = ?;
        """, (new_qty, purchase_price, new_total, line_id))
    else:
        line_total = float(quantity) * float(purchase_price)
        inventory_id = f"INV_{invoice_id}_{product_id}"
        cur.execute("""
            INSERT INTO InvoiceLines (InvoiceId, ProductId, PurchasePrice, Quantity, LineTotal)
            VALUES (?, ?, ?, ?, ?);
        """, (invoice_id, product_id, purchase_price, quantity, line_total))

    conn.commit()

    # ✅ Print the updated row only
    print("📦 UPDATED PURCHASE ROW (Joined View)")
    print("=" * 95)
    cur.execute("""
        SELECT
            c.CityName,
            s.StoreId,
            v.VendorName,
            p.ProductName,
            p.Size,
            i.InvoiceDate,
            il.Quantity,
            ROUND(il.PurchasePrice, 2) AS PurchasePrice,
            ROUND(il.LineTotal, 2) AS LineTotal
        FROM InvoiceLines il
        JOIN Invoices i ON il.InvoiceId = i.InvoiceId
        JOIN Vendors v ON i.VendorNumber = v.VendorNumber
        JOIN Products p ON il.ProductId = p.ProductId
        JOIN Stores s ON i.StoreId = s.StoreId
        JOIN Cities c ON s.CityId = c.CityId
        WHERE c.CityName = ?
          AND s.StoreId = ?
          AND p.ProductName = ?
          AND p.Size = ?
          AND v.VendorName = ?
          AND i.InvoiceDate = ?;
    """, (city, store_id, product_name, size, vendor_name, invoice_date))
    rows = cur.fetchall()

    if not rows:
        print("(no matching updated row found)")
    else:
        col_names = [desc[0] for desc in cur.description]
        print(" | ".join(col_names))
        for row in rows:
            # format floats cleanly with two decimals
            formatted = tuple(round(x, 2) if isinstance(x, float) else x for x in row)
            print(formatted)

    conn.close()





def update_sales(city, store_id, product_name, size, sale_date, quantity, sale_price=None):
    """
    Records or updates a sale entry.
    - Verifies City, Store, Product exist.
    - Uses existing sale price if not provided.
    - Updates/creates sale and reduces inventory in InvoiceLines.
    - Prints sale record and updated inventory state.
    """

    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    # 1️⃣ Verify City
    cur.execute("SELECT CityId FROM Cities WHERE CityName = ?;", (city,))
    city_row = cur.fetchone()
    if not city_row:
        print(f"❌ City '{city}' not found. Aborting sale.")
        conn.close()
        return
    city_id = city_row[0]

    # 2️⃣ Verify Store
    cur.execute("SELECT CityId FROM Stores WHERE StoreId = ?;", (store_id,))
    store_row = cur.fetchone()
    if not store_row:
        print(f"❌ Store '{store_id}' not found. Aborting sale.")
        conn.close()
        return
    if store_row[0] != city_id:
        print(f"❌ Store {store_id} does not belong to city '{city}'. Aborting sale.")
        conn.close()
        return

    # 3️⃣ Verify Product
    cur.execute("SELECT ProductId FROM Products WHERE ProductName = ? AND Size = ?;", (product_name, size))
    product_row = cur.fetchone()
    if not product_row:
        print(f"❌ Product '{product_name}' ({size}) not found. Aborting sale.")
        conn.close()
        return
    product_id = product_row[0]

    # 4️⃣ Determine Sale Price (get from last sale if not provided)
    if sale_price is None:
        cur.execute("""
            SELECT SalePrice 
            FROM Sales s
            JOIN Products p ON s.ProductId = p.ProductId
            WHERE p.ProductName = ?
            ORDER BY s.SaleId DESC
            LIMIT 1;
        """, (product_name,))
        row = cur.fetchone()
        if not row:
            print(f"❌ No sale price found for '{product_name}'. Please specify sale_price.")
            conn.close()
            return
        sale_price = float(row[0])
    else:
        sale_price = float(sale_price)

    total_amount = float(quantity) * sale_price

    # 5️⃣ Get available inventory for this product (sum of InvoiceLines)
    cur.execute("""
        SELECT SUM(Quantity) 
        FROM InvoiceLines il
        JOIN Products p ON il.ProductId = p.ProductId
        JOIN Invoices i ON il.InvoiceId = i.InvoiceId
        WHERE i.StoreId = ? AND p.ProductName = ?;
    """, (store_id, product_name))
    inv_row = cur.fetchone()
    available_stock = inv_row[0] if inv_row and inv_row[0] is not None else 0

    if available_stock < quantity:
        print(f"❌ Not enough stock for '{product_name}'. Available: {available_stock}, Requested: {quantity}")
        conn.close()
        return

    # 6️⃣ Update or Insert Sale record
    cur.execute("""
        SELECT SaleId, Quantity 
        FROM Sales
        WHERE StoreId = ? AND ProductId = ? AND SaleDate = ?;
    """, (store_id, product_id, sale_date))
    sale_row = cur.fetchone()

    if sale_row:
        sale_id, old_qty = sale_row
        new_qty = old_qty + quantity
        new_total = new_qty * sale_price
        cur.execute("""
            UPDATE Sales
            SET Quantity = ?, SalePrice = ?, TotalAmount = ?
            WHERE SaleId = ?;
        """, (new_qty, sale_price, new_total, sale_id))
    else:
        cur.execute("""
            INSERT INTO Sales (StoreId, ProductId, SaleDate, Quantity, SalePrice, TotalAmount)
            VALUES (?, ?, ?, ?, ?, ?);
        """, (store_id, product_id, sale_date, quantity, sale_price, total_amount))

    # 7️⃣ Deduct sold quantity from InvoiceLines (inventory)
    cur.execute("""
        SELECT InvoiceLineId, Quantity 
        FROM InvoiceLines 
        WHERE ProductId = ? 
        ORDER BY InvoiceLineId ASC;
    """, (product_id,))
    invoice_lines = cur.fetchall()

    remaining_to_deduct = quantity
    for inv_id, inv_qty in invoice_lines:
        if remaining_to_deduct <= 0:
            break
        if inv_qty <= remaining_to_deduct:
            # Deduct full line
            cur.execute("UPDATE InvoiceLines SET Quantity = 0 WHERE InvoiceLineId = ?;", (inv_id,))
            remaining_to_deduct -= inv_qty
        else:
            # Partial deduction
            new_qty = inv_qty - remaining_to_deduct
            cur.execute("UPDATE InvoiceLines SET Quantity = ? WHERE InvoiceLineId = ?;", (new_qty, inv_id))
            remaining_to_deduct = 0

    conn.commit()

    # ✅ Print the Sale Row
    print("🛒 SALE RECORDED & INVENTORY UPDATED")
    print("=" * 90)
    cur.execute("""
        SELECT 
            c.CityName,
            s.StoreId,
            p.ProductName,
            p.Size,
            sa.SaleDate,
            sa.Quantity,
            ROUND(sa.SalePrice, 2) AS SalePrice,
            ROUND(sa.TotalAmount, 2) AS TotalAmount
        FROM Sales sa
        JOIN Stores s ON sa.StoreId = s.StoreId
        JOIN Cities c ON s.CityId = c.CityId
        JOIN Products p ON sa.ProductId = p.ProductId
        WHERE c.CityName = ? AND s.StoreId = ? AND p.ProductName = ? AND p.Size = ? AND sa.SaleDate = ?;
    """, (city, store_id, product_name, size, sale_date))

    sale_rows = cur.fetchall()
    col_names = [desc[0] for desc in cur.description]
    print(" | ".join(col_names))
    for row in sale_rows:
        formatted = tuple(round(x, 2) if isinstance(x, float) else x for x in row)
        print(formatted)

    # ✅ Print Updated Inventory
    print("\n📦 INVENTORY AFTER SALE")
    print("=" * 90)
    cur.execute("""
        SELECT 
            p.ProductName,
            p.Size,
            SUM(il.Quantity) AS RemainingStock
        FROM InvoiceLines il
        JOIN Products p ON il.ProductId = p.ProductId
        JOIN Invoices i ON il.InvoiceId = i.InvoiceId
        WHERE i.StoreId = ? AND p.ProductName = ?
        GROUP BY p.ProductName, p.Size;
    """, (store_id, product_name))
    inv_rows = cur.fetchall()
    print("ProductName | Size | RemainingStock")
    for row in inv_rows:
        print(row)

    conn.close()





def read_product_across_locations(product_name):
    """
    Prints all stores and cities where a given product exists (invoices/inventory).
    Shows: Store, City, ProductName, Size, Quantity.
    """

    conn = sqlite3.connect("inventory.db")
    cur = conn.cursor()

    print(f"📦 INVENTORY LOCATIONS FOR PRODUCT: {product_name}")
    print("=" * 100)

    query = """
        SELECT 
            s.StoreId AS Store,
            c.CityName AS City,
            p.ProductName AS Product,
            p.Size AS Size,
            SUM(il.Quantity) AS Quantity
        FROM InvoiceLines il
        JOIN Invoices i ON il.InvoiceId = i.InvoiceId
        JOIN Stores s ON i.StoreId = s.StoreId
        JOIN Cities c ON s.CityId = c.CityId
        JOIN Products p ON il.ProductId = p.ProductId
        WHERE p.ProductName = ?
        GROUP BY s.StoreId, c.CityName, p.ProductName, p.Size
        ORDER BY c.CityName, s.StoreId;
    """

    cur.execute(query, (product_name,))
    rows = cur.fetchall()

    if not rows:
        print(f"(no records found for product '{product_name}')")
    else:
        col_names = [desc[0] for desc in cur.description]
        print(" | ".join(col_names))
        print("-" * 100)
        for row in rows:
            print(row)

    conn.close()
