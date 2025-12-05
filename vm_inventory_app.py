import streamlit as st
import pandas as pd
import numpy as np
import re
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode

st.set_page_config(page_title="VM Inventory", layout="wide")

# ==========================================
# FUNCTIONS
# ==========================================

def deduplicate_columns(cols):
    """Adds .1, .2, .3 to duplicate column names"""
    seen = {}
    new_cols = []
    for col in cols:
        if col in seen:
            seen[col] += 1
            new_cols.append(f"{col}.{seen[col]}")
        else:
            seen[col] = 0
            new_cols.append(col)
    return new_cols


def auto_detect_header(df):
    """Detect first row that looks like a header"""
    for i, row in df.iterrows():
        if row.notna().sum() >= 3:
            return i
    return None


def extract_vm_number(name):
    """Extract numeric part of VM Name"""
    match = re.search(r"(\d+)", str(name))
    return int(match.group(1)) if match else 0


# ==========================================
# UPLOAD FILE UI
# ==========================================
st.title("📂 VM / Server Inventory Analysis")

file = st.file_uploader("Upload Excel File", type=["xlsx", "xls"])

if not file:
    st.info("Please upload an Excel file to continue.")
    st.stop()

# Load file without header
raw_df = pd.read_excel(file, header=None)

# Detect header row
hdr_index = auto_detect_header(raw_df)
if hdr_index is None:
    st.error("❌ Could not detect header row")
    st.stop()

# Make header
df = raw_df.copy()
df.columns = df.iloc[hdr_index]
df = df.iloc[hdr_index + 1:]  # data starts after header
df.reset_index(drop=True, inplace=True)

# Clean headers
df.columns = df.columns.fillna("Unknown")
df.columns = df.columns.astype(str).str.replace("\n", " ").str.strip()
df.columns = deduplicate_columns(df.columns)
df.columns = [col if col.strip() != "" else "Unknown" for col in df.columns]

# Cleanup data
df = df.dropna(axis=1, how="all")  # drop empty columns
df = df.dropna(axis=0, how="all")  # drop empty rows

# ==========================================
# SORT Sr. No and VM Name
# ==========================================
if "Sr. No" in df.columns:
    df["Sr. No"] = pd.to_numeric(df["Sr. No"], errors="coerce")
    df = df.sort_values(by="Sr. No")
    df.reset_index(drop=True, inplace=True)

if "VM Name" in df.columns:
    df["VM_Num"] = df["VM Name"].apply(extract_vm_number)
    df = df.sort_values(by="VM_Num")
    df.reset_index(drop=True, inplace=True)

# ==========================================
# NORMALIZE TYPE COLUMN
# ==========================================
type_col = None
for col in df.columns:
    if "TYPE" in col.upper():
        df[col] = df[col].astype(str).str.upper().str.strip()
        type_col = col
        break

# ==========================================
# FILTER UI (KEEP NA AS OTHER)
# ==========================================
st.subheader("🔍 Filters")

filters = {}

for col in df.columns:
    # unique non-null values
    unique = df[col].dropna().unique()
    
    # add "Other" option for NA/blank
    options = list(unique) + ["Other"]

    selected = st.multiselect(
        f"Filter {col}",
        options=options,
        default=options
    )
    
    filters[col] = selected

# Apply filters
for col, values in filters.items():
    # Build mask
    mask = df[col].isin(values)

    # If user selected "Other", include NA/empty
    if "Other" in values:
        mask = mask | df[col].isna() | (df[col].astype(str).str.strip() == "")

    df = df[mask]


# ==========================================
# MASTER/SLAVE + FW DETECTION
# ==========================================
if "VM Name" in df.columns:

    if df.empty:
        st.subheader("🖥️ Master/Slave & Firewall Analysis")
        st.warning("⚠ No records found based on filter selection.")
    else:
        st.subheader("🖥️ Master/Slave & Firewall Analysis")

        grouped = []
        for num in df["VM_Num"].unique():
            group = df[df["VM_Num"] == num]

            master = group[group["VM Name"].str.contains("MASTER", case=False)]
            slave = group[group["VM Name"].str.contains("SLAVE", case=False)]

            master_name = master["VM Name"].iloc[0] if not master.empty else ""
            slave_name = slave["VM Name"].iloc[0] if not slave.empty else ""

            # Others
            other = group[~group["VM Name"].str.contains("MASTER|SLAVE", case=False)]["VM Name"].tolist()
            other_str = ", ".join(other)

            # FW Type
            fw_type = ""
            for name in [master_name, slave_name] + other:
                if "FW" in str(name).upper():
                    fw_type = "Firewall"
                    break

            grouped.append({
                "No": num,
                "Master VM": master_name,
                "Slave VM": slave_name,
                "Other(s)": other_str,
                "FW Type": fw_type
            })

        result = pd.DataFrame(grouped)

        if result.empty:
            st.warning("⚠ No records found based on filter selection.")
        else:
            st.dataframe(result, use_container_width=True)

            # Optional summary stats
            st.write("### 🔹 Master/Slave Counts")
            st.write(f"Total unique VM numbers: {len(result)}")
            st.write(f"Master VMs: {result['Master VM'].replace('', np.nan).count()}")
            st.write(f"Slave VMs: {result['Slave VM'].replace('', np.nan).count()}")
            st.write(f"Firewall VMs: {result['FW Type'].replace('', np.nan).count()}")

            # Download result
            csv = result.to_csv(index=False)
            st.download_button("Download Master/Slave & FW CSV", csv, "vm_master_slave_fw.csv")

# ==========================================
# DISPLAY MAIN TABLE
# ==========================================

# ==========================================
# DISPLAY MAIN TABLE WITH FILTERS
# ==========================================

st.subheader("📄 Data Preview (With Filters)")

gb = GridOptionsBuilder.from_dataframe(df)

# Enable filtering on all columns
gb.configure_default_column(
    filter=True,
    sortable=True,
    resizable=True,
)

# Add pagination
gb.configure_pagination(paginationAutoPageSize=False, paginationPageSize=100)

# Allow multiple row selection (optional)
gb.configure_selection('multiple', use_checkbox=True)

grid_options = gb.build()

grid_response = AgGrid(
    df,
    gridOptions=grid_options,
    update_mode=GridUpdateMode.MODEL_CHANGED,
    fit_columns_on_grid_load=True
)

# This gives back filtered data
filtered_df = grid_response["data"]

st.write("### 🔍 Filtered Records Count:", len(filtered_df))

# ==========================================
# SUMMARY STATISTICS
# ==========================================
st.subheader("📊 Summary Statistics")

# ---- TYPE COUNTS -----
if type_col:
    st.write("### ➤ Count by Type")
    type_counts = df[type_col].value_counts(dropna=False)
    st.bar_chart(type_counts)
    st.table(type_counts)
    st.info(f"Detected TYPE column: **{type_col}**")
else:
    st.warning("⚠ TYPE column not found in file")

# ---- CPU / RAM / HDD TOTALS -----
numeric_cols = ["CPU", "CPU (Core)", "RAM", "RAM (GB)", "HDD", "HDD (GB)"]

st.write("---")
st.write("### ➤ Resource Totals")
for col in numeric_cols:
    for c in df.columns:
        if col.upper() in c.upper():
            try:
                df[c] = pd.to_numeric(df[c], errors="coerce")
                total = df[c].sum()
                st.write(f"**Total {c}:** {total}")
            except:
                pass



# ==========================================
# FINAL SUMMARY STATISTICS (CUSTOM FORMAT)
# ==========================================
st.subheader("📘 Final Resource Summary")

# Total Resources
total_resources = len(df)

# VM / LB / FW
vm_count = df[~df["VM Name"].str.contains("FW|LB", case=False, na=False)].shape[0]
lb_count = df[df["VM Name"].str.contains("LB", case=False, na=False)].shape[0]
fw_count = df[df["VM Name"].str.contains("FW", case=False, na=False)].shape[0]

# App / DB / OS detection
def detect_os(val):
    val = str(val).upper()
    if "WIN" in val:
        return "Windows"
    if "CENT" in val:
        return "CentOS"
    if "RHEL" in val:
        return "RHEL"
    if "UBUNT" in val:
        return "Ubuntu"
    return "NA"

df["OS"] = df["VM Name"].apply(detect_os)

# App / DB type counts
app_count = df[df[type_col].str.contains("APP", case=False, na=False)].shape[0]
db_count = df[df[type_col].str.contains("DB", case=False, na=False)].shape[0]
na_count = df[df[type_col].isna() | (df[type_col] == "")].shape[0]

# OS split (App side)
app_os = df[df[type_col].str.contains("APP", case=False, na=False)]["OS"].value_counts()

# OS split (DB side)
db_os = df[df[type_col].str.contains("DB", case=False, na=False)]["OS"].value_counts()

# === DISPLAY TABLE ===
st.write("### 🧮 Summary Table")

summary = pd.DataFrame({
    "Total Resources": [total_resources],
    "VM": [vm_count],
    "LB": [lb_count],
    "FW": [fw_count],
    "App": [app_count],
    "DB": [db_count],
    "NA": [na_count],
})

st.table(summary)

 


# ==========================================
# EXPORT CLEANED DATA
# ==========================================
# st.subheader("⬇ Download Cleaned Data")
# csv_main = df.to_csv(index=False)
# st.download_button("Download CSV", csv_main, "cleaned_inventory.csv")
