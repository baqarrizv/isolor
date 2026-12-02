import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.io as pio
import requests
import re
import os
from io import BytesIO


@st.cache_data(ttl=300, max_entries=3, show_spinner=False)
def read_excel_cached(file_bytes):
    """Reuse parsed workbook data across Streamlit reruns for five minutes."""
    return pd.read_excel(BytesIO(file_bytes))


@st.cache_data(ttl=300, max_entries=3, show_spinner=False)
def download_bytes_cached(url):
    """Reuse downloaded source bytes across reruns; refresh at most every five minutes."""
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.content


def move_selected_date(step):
    """Move the active date using the current, newest-first options."""
    options = st.session_state.get("date_options", [])
    selected = st.session_state.get("selected_date_widget")
    if not options:
        return
    current_index = options.index(selected) if selected in options else 0
    target_index = max(0, min(len(options) - 1, current_index + step))
    st.session_state["selected_date_widget"] = options[target_index]


def build_hover_customdata(df, value_cols, work_mode_col=None):
    """Hover data for a chart: one tuple per row, numbers as '12.34'
    (blank readings shown as 0.00), then the work mode text if given.

    Same output as looping over df.iterrows(), but done column by column.
    """
    columns = []
    for col in value_cols:
        columns.append(df[col].where(df[col].notna(), 0).map("{:.2f}".format).tolist())
    if work_mode_col:
        columns.append(df[work_mode_col].map(str).tolist())
    if not columns:
        return [() for _ in range(len(df))]
    return list(zip(*columns))


def _reading_or_zero(df, col):
    """Whole-column version of `row.get(col, 0) or 0`: a missing column counts
    as 0, blank (NaN) readings stay blank. Returns None for non-number columns,
    so the caller can fall back to the row-by-row rule."""
    if col not in df.columns:
        return pd.Series(0, index=df.index)
    series = df[col]
    if not pd.api.types.is_numeric_dtype(series):
        return None
    return series


def classify_rows(df, conditions, labels, default, fallback):
    """Label every row with the first matching condition (np.select), or run the
    original row-by-row `fallback` when any input column is not numeric."""
    if conditions is None:
        return df.apply(fallback, axis=1)
    return pd.Series(np.select(conditions, labels, default=default), index=df.index, dtype=object)


from drive_loader import (
    find_drive_file_id_in_folder_page,
    find_first_drive_file_in_folder_page,
    format_drive_time,
    get_drive_file_id_from_string,
    list_drive_files_by_time,
)



# Mobile-friendly page config
st.set_page_config(
    page_title="Inverter Analytics.",
    page_icon="🔋",
    layout="wide",
    initial_sidebar_state="collapsed"
)

if st.session_state.get("ui_theme") not in {"Dark", "Light"}:
    st.session_state["ui_theme"] = "Dark"
ui_theme = st.session_state["ui_theme"]
is_dark_theme = ui_theme == "Dark"
plotly_template = "plotly_dark" if is_dark_theme else "plotly_white"
pio.templates.default = plotly_template
px.defaults.template = plotly_template

theme_background = "#0b1220" if is_dark_theme else "#f3f6fb"
theme_sidebar = "#101a2a" if is_dark_theme else "#eaf0f7"
theme_text = "#edf3fb" if is_dark_theme else "#172435"
theme_muted_text = "#a6b3c5" if is_dark_theme else "#617187"
theme_surface = "#141f30" if is_dark_theme else "#ffffff"
theme_input = "#101a29" if is_dark_theme else "#ffffff"
theme_border = "#2b3a50" if is_dark_theme else "#dce4ee"
theme_accent = "#087f70"
theme_accent_hover = "#06695e"
theme_disabled_background = "#263348" if is_dark_theme else "#e4eaf2"
theme_disabled_text = "#a6b3c5" if is_dark_theme else "#617187"
theme_success_background = "#12382f" if is_dark_theme else "#e5f6ef"
theme_success_text = "#79e2bc" if is_dark_theme else "#176b4d"
theme_css = """
<style>
:root {
    color-scheme: __COLOR_SCHEME__;
    --background-color: __BACKGROUND__;
    --secondary-background-color: __SIDEBAR__;
    --text-color: __TEXT__;
    --primary-color: __ACCENT__;
    --font: "Inter", "Aptos", "Segoe UI", sans-serif;
}
.stApp, [data-testid="stAppViewContainer"] {
    background-color: __BACKGROUND__ !important;
    color: __TEXT__ !important;
    font-family: var(--font) !important;
}
[data-testid="stHeader"] {
    background: transparent !important;
}
section[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
    background-color: __SIDEBAR__ !important;
}
[data-testid="stMarkdownContainer"], [data-testid="stMetricLabel"],
[data-testid="stMetricValue"], label, h1, h2, h3, p {
    color: __TEXT__;
    font-family: var(--font) !important;
}
h1, h2, h3 {
    letter-spacing: -0.025em;
}
h1 {
    font-size: 2.3rem !important;
    font-weight: 750 !important;
    line-height: 1.15 !important;
}
h2 {
    font-size: 1.55rem !important;
    line-height: 1.25 !important;
}
h3 {
    font-size: 1.2rem !important;
    line-height: 1.3 !important;
}
p {
    font-size: 1rem;
    line-height: 1.55;
}
[data-testid="stCaptionContainer"], [data-testid="stHelp"] {
    color: __MUTED_TEXT__ !important;
}
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"],
[data-testid="stMetric"], [data-testid="stDataFrame"],
[data-testid="stTable"] {
    background-color: __SURFACE__;
    border-color: __BORDER__;
    border-radius: 14px;
}
[data-testid="stMetric"] {
    padding: 1rem 1.1rem;
    border: 1px solid __BORDER__;
    box-shadow: 0 5px 18px rgba(10, 25, 45, 0.08);
    transition: transform 160ms ease, box-shadow 160ms ease;
}
[data-testid="stMetric"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 9px 24px rgba(10, 25, 45, 0.14);
}
[data-testid="stMetricValue"] {
    font-weight: 700 !important;
    font-size: 1.65rem !important;
    line-height: 1.2 !important;
}
[data-testid="stMetricValue"] * {
    font-size: inherit !important;
}
input, textarea, [data-baseweb="select"] > div,
[data-baseweb="input"] > div, [data-baseweb="textarea"] > div {
    background-color: __INPUT__ !important;
    color: __TEXT__ !important;
    border-color: __BORDER__ !important;
    border-radius: 10px !important;
}
input[type="radio"], input[type="checkbox"] {
    accent-color: __ACCENT__ !important;
}
[data-testid="stExpander"] {
    border: 1px solid __BORDER__;
    overflow: hidden;
}
[data-testid="stButton"] button, [data-testid="stDownloadButton"] button {
    border: 1px solid __ACCENT__ !important;
    border-radius: 10px !important;
    background: __ACCENT__ !important;
    color: #ffffff !important;
    font-weight: 650 !important;
    transition: transform 150ms ease, filter 150ms ease;
}
[data-testid="stButton"] button:hover, [data-testid="stDownloadButton"] button:hover {
    background: __ACCENT_HOVER__ !important;
    border-color: __ACCENT_HOVER__ !important;
    transform: translateY(-1px);
}
[data-testid="stButton"] button:disabled {
    background-color: __DISABLED_BACKGROUND__ !important;
    border-color: __BORDER__ !important;
    color: __DISABLED_TEXT__ !important;
    opacity: 1 !important;
    transform: none !important;
}
[data-testid="stAlert"][kind="success"] {
    background-color: __SUCCESS_BACKGROUND__ !important;
    border-radius: 12px;
}
[data-testid="stAlert"][kind="success"] * {
    color: __SUCCESS_TEXT__ !important;
}
[data-testid="stFileUploader"] section {
    border-color: __BORDER__ !important;
    border-radius: 12px !important;
}
@media (prefers-reduced-motion: reduce) {
    [data-testid="stMetric"], [data-testid="stButton"] button,
    [data-testid="stDownloadButton"] button {
        transition: none !important;
    }
}
</style>
"""
theme_css = (
    theme_css.replace("__BACKGROUND__", theme_background)
    .replace("__SIDEBAR__", theme_sidebar)
    .replace("__SURFACE__", theme_surface)
    .replace("__INPUT__", theme_input)
    .replace("__TEXT__", theme_text)
    .replace("__BORDER__", theme_border)
    .replace("__ACCENT__", theme_accent)
    .replace("__ACCENT_HOVER__", theme_accent_hover)
    .replace("__MUTED_TEXT__", theme_muted_text)
    .replace("__DISABLED_BACKGROUND__", theme_disabled_background)
    .replace("__DISABLED_TEXT__", theme_disabled_text)
    .replace("__SUCCESS_BACKGROUND__", theme_success_background)
    .replace("__SUCCESS_TEXT__", theme_success_text)
    .replace("__COLOR_SCHEME__", "dark" if is_dark_theme else "light")
)
st.markdown(theme_css, unsafe_allow_html=True)

# Custom CSS for mobile responsiveness
st.markdown("""
<style>
    /* Mobile-first responsive styles */
    @media (max-width: 768px) {
        .stApp,
        .stApp .main,
        section[data-testid="stSidebar"] {
            margin: 0 auto !important;
            max-width: 100% !important;
            min-width: 0 !important;
        }

        h1 {
            font-size: 1.55rem !important;
            line-height: 1.2 !important;
        }
        h2 {
            font-size: 1.15rem !important;
            line-height: 1.3 !important;
        }
        h3 {
            font-size: 1rem !important;
        }
        p, label {
            font-size: 0.9rem !important;
            line-height: 1.45 !important;
        }
        div[data-testid="stMetric"] {
            padding: 0.65rem !important;
            border-radius: 12px !important;
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.8rem !important;
            line-height: 1.25 !important;
            white-space: normal !important;
            overflow: visible !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: clamp(1rem, 4.2vw, 1.2rem) !important;
            line-height: 1.2 !important;
        }
        [data-testid="stButton"] button {
            font-size: 0.9rem !important;
            min-height: 2.6rem;
        }
        .block-container {
            padding-top: 0.75rem !important;
            padding-bottom: 0.75rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }

        [data-testid="stHorizontalBlock"] {
            gap: 0.5rem !important;
            flex-wrap: wrap !important;
        }
        [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            box-sizing: border-box !important;
            flex: 0 0 100% !important;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            margin-bottom: 0.35rem;
        }
        /* Keep the five daily energy cards in a compact, readable two-column grid. */
        [data-testid="stHorizontalBlock"]:has(> [data-testid="column"]:nth-child(5)) > [data-testid="column"] {
            flex: 0 0 calc(50% - 0.25rem) !important;
            width: calc(50% - 0.25rem) !important;
            max-width: calc(50% - 0.25rem) !important;
        }
        /* Put date navigation buttons side by side, with the date below them. */
        [data-testid="stHorizontalBlock"]:has(h2) > [data-testid="column"]:nth-child(1) {
            order: 1;
            flex: 0 0 calc(50% - 0.25rem) !important;
            width: calc(50% - 0.25rem) !important;
            max-width: calc(50% - 0.25rem) !important;
        }
        [data-testid="stHorizontalBlock"]:has(h2) > [data-testid="column"]:nth-child(3) {
            order: 2;
            flex: 0 0 calc(50% - 0.25rem) !important;
            width: calc(50% - 0.25rem) !important;
            max-width: calc(50% - 0.25rem) !important;
        }
        [data-testid="stHorizontalBlock"]:has(h2) > [data-testid="column"]:nth-child(2) {
            order: 3;
        }
        [data-testid="stMetric"] {
            height: 100%;
            padding: 0.6rem !important;
        }
    }
    
    /* Make charts full width on mobile */
    div[data-testid="stPlotlyChart"],
    div[data-testid="stPlotlyChart"] > div,
    div[data-testid="stPlotlyChart"] > div > div {
        width: 100% !important;
        min-width: unset !important;
    }
    
    /* Better spacing for mobile */
    .block-container {
        padding-top: 1rem;
        padding-bottom: 1rem;
    }
    
    /* Prevent long content from forcing columns wider than their container. */
    div[data-testid="column"] {
        min-width: 0 !important;
    }
    /* Additional responsive helpers */
    @media (max-width: 768px) {
        section[data-testid="stSidebar"] {
            width: min(85vw, 320px) !important;
            max-width: 85vw !important;
        }
        div[data-testid="stRadio"] [role="radiogroup"] {
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 0.5rem 1rem !important;
            justify-content: flex-start !important;
        }
        div[data-testid="stPlotlyChart"] {
            min-height: 320px !important;
        }
    }
</style>

""", unsafe_allow_html=True)

title_col, theme_col = st.columns([3, 1])
with title_col:
    st.title("🔋 Inverter Energy Dashboard")
with theme_col:
    st.radio("Appearance", ["Dark", "Light"], horizontal=True, key="ui_theme")
st.markdown("Load inverter data to view daily energy, power-source activity and battery charging.")

# Initialize session state for dataframe and date options
if "df" not in st.session_state:
    st.session_state["df"] = None
if "drive_auto_loaded" not in st.session_state:
    st.session_state["drive_auto_loaded"] = False
# Drive auto-refresh: which file is on screen, the newest file seen in the
# folder, the last file an automatic load tried, and whether to keep following
# the newest file (off after the user picks an older file by hand)
for _key, _default in (
    ("drive_loaded_file_id", None),
    ("drive_seen_newest_id", None),
    ("drive_last_auto_try_id", None),
    ("drive_follow_latest", True),
):
    if _key not in st.session_state:
        st.session_state[_key] = _default

# How often an open page re-checks the Drive folder for a newer file
DRIVE_RECHECK_SECONDS = 120


@st.fragment(run_every=DRIVE_RECHECK_SECONDS)
def watch_drive_folder(folder_url):
    """Re-read the folder list now and then; rerun the page when a newer file appears."""
    try:
        files, _ = list_drive_files_by_time(folder_url)
    except Exception:
        return
    if files and files[0][0] != st.session_state.get("drive_seen_newest_id"):
        st.rerun(scope="app")
if "date_options" not in st.session_state:
    st.session_state["date_options"] = []
if "selected_date" not in st.session_state:
    st.session_state["selected_date"] = None

# Option to choose data source - Default is Fetch from Drive for automatic latest-file loading
with st.expander("📊 Load Your Data", expanded=False):
    data_source = st.radio("Choose a data source:", ["🔗 Google Sheet Link", "📁 Upload Excel File", "📂 Fetch from Drive"], horizontal=True, index=2)

    # Default Google Sheet URL (hardcoded)
    DEFAULT_SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTy3qIf4XMXKwCzy4jhWksU5wm3KqYeqvFWVSusIehRxvn783TJwoBljQdkYiE5wETGaIsY_rSGl0P3/pub?output=xlsx"

    if data_source == "🔗 Google Sheet Link":
        # Google Sheet option - use hardcoded URL by default
        use_custom_sheet = st.checkbox("Use a different Google Sheet", value=False)
        
        if use_custom_sheet:
            sheet_url = st.text_input("🔗 Google Sheet URL",
                                      placeholder="https://docs.google.com/spreadsheets/d/e/.../pub?output=xlsx")
        else:
            sheet_url = DEFAULT_SHEET_URL
            st.info(f"📋 Using default Google Sheet")
        
        try:
            with st.spinner("Loading Google Sheet..."):
                # Fetch the sheet
                sheet_bytes = download_bytes_cached(sheet_url)
                st.session_state["df"] = read_excel_cached(sheet_bytes)
            st.success("Google Sheet Loaded Successfully ✅")
        except Exception as e:
            st.error(f"⚠️ Error loading Google Sheet: {str(e)}")
            st.info("Make sure the sheet is published to web and you have the correct URL.")
    elif data_source == "📂 Fetch from Drive":
        # Drive folder URL (pre-filled for convenience) and file id/filename input
        folder_url = st.text_input("📁 Drive Folder URL (optional)", value="https://drive.google.com/drive/folders/1dazVdDTcKTehgIe36jmP2uqNqkqAYPw5")
        drive_file = st.text_input("Enter Drive file URL, file id or filename (e.g. 17840308811634.xlsx)")
        st.caption("Leave the file name blank to load the newest spreadsheet in this folder.")

        fetch_drive_button = st.button("Fetch from Drive", key="fetch_drive_main")
        auto_fetch_drive = False
        newer_file_found = False
        following_folder = not drive_file and folder_url
        if following_folder and fetch_drive_button:
            st.session_state["drive_follow_latest"] = True
        if following_folder and st.session_state["drive_follow_latest"]:
            if not st.session_state["drive_auto_loaded"]:
                # First visit: load the newest file once
                auto_fetch_drive = True
                st.session_state["drive_auto_loaded"] = True
            else:
                # Later runs: load again only when a newer file has appeared,
                # and try each new file automatically only once
                try:
                    current_files, _ = list_drive_files_by_time(folder_url)
                except Exception:
                    current_files = []
                if current_files:
                    newest_id = current_files[0][0]
                    st.session_state["drive_seen_newest_id"] = newest_id
                    if (newest_id != st.session_state["drive_loaded_file_id"]
                            and newest_id != st.session_state["drive_last_auto_try_id"]):
                        auto_fetch_drive = True
                        newer_file_found = True
                        st.session_state["drive_last_auto_try_id"] = newest_id

        if fetch_drive_button or auto_fetch_drive:
            if newer_file_found and not fetch_drive_button:
                st.info("A newer file was added to the Drive folder. Loading it...")
            elif auto_fetch_drive:
                st.info("Automatically loading latest file from shared Drive folder...")
            try:
                with st.spinner("Loading Drive file..."):
                    if not newer_file_found:
                        # On an automatic refresh keep the current data until the new file loads
                        st.session_state["df"] = None
                    file_id = None
                    filename = None

                    file_id = get_drive_file_id_from_string(drive_file)

                    if file_id is None and drive_file:
                        if drive_file.lower().endswith(('.xlsx', '.xls')):
                            filename = drive_file.strip()
                        elif drive_file.startswith('http'):
                            file_id = get_drive_file_id_from_string(drive_file)

                    # Try latest-file heuristic if no id/filename provided and folder is given
                    if file_id is None and not filename and folder_url:
                        if fetch_drive_button:
                            # Manual fetch: re-read the folder instead of the 60-second cached listing
                            list_drive_files_by_time.clear()
                        drive_files, list_method = list_drive_files_by_time(folder_url)
                        if drive_files:
                            fid, fname, fmod = drive_files[0]
                            file_id = fid
                            st.session_state["drive_seen_newest_id"] = fid
                            st.session_state["drive_last_auto_try_id"] = fid
                            when = f" (modified {format_drive_time(fmod)})" if fmod is not None else ""
                            st.info(f"Loading latest file from folder: {fname}{when} — by {list_method}")
                        else:
                            fid, fname = find_first_drive_file_in_folder_page(folder_url)
                            if fid:
                                file_id = fid
                                st.info(f"Loading first file found in folder: {fname}")

                    # If filename supplied, try to find its id in the folder page
                    if file_id is None and filename and folder_url:
                        file_id = find_drive_file_id_in_folder_page(folder_url, filename)
                        if file_id:
                            st.info(f"Found file id for {filename} from folder page.")

                    if file_id:
                        uc = f"https://drive.google.com/uc?export=download&id={file_id}"
                        drive_bytes = download_bytes_cached(uc)
                        st.session_state["df"] = read_excel_cached(drive_bytes)
                        st.session_state["drive_loaded_file_id"] = file_id
                        st.success("Drive file loaded successfully ✅")
                    elif filename and folder_url:
                        st.error("Could not find this spreadsheet. Check the file link and folder access, or choose it from the list below.")
                    else:
                        st.error("Could not find the spreadsheet. Check the Drive link or choose a file from the list below.")
            except Exception as e:
                st.error(f"⚠️ Error loading from Drive: {e}")

        # If the file field is blank and a folder URL is provided, show a selectable listing + actions
        if st.session_state["df"] is None and not drive_file and folder_url:
            st.markdown("**Spreadsheets available in this shared folder:**")
            timed_files, _ = list_drive_files_by_time(folder_url)
            files = [(fid, name) for fid, name, _ in timed_files]
            if not files:
                st.info("No spreadsheets were found. Check the folder link and sharing permissions.")
            else:
                # Display selectbox with friendly labels, newest first
                display_names = []
                for fid, name, fmod in timed_files:
                    label = name if name and name != fid else fid
                    if fmod is not None:
                        label += f" — {format_drive_time(fmod)}"
                    display_names.append(label)
                choice = st.selectbox("Choose a spreadsheet to load:", options=list(range(len(display_names))), format_func=lambda i: display_names[i])
                selected_fid, selected_name = files[choice]

                col_load = st.columns([1])[0]
                with col_load:
                    if st.button("Load selected file", key="load_selected_drive_file"):
                        try:
                            with st.spinner("Loading selected Drive file..."):
                                uc = f"https://drive.google.com/uc?export=download&id={selected_fid}"
                                drive_bytes = download_bytes_cached(uc)
                                st.session_state["df"] = read_excel_cached(drive_bytes)
                            st.session_state["drive_loaded_file_id"] = selected_fid
                            # Picking an older file stops automatic switching to the newest one
                            st.session_state["drive_follow_latest"] = selected_fid == files[0][0]
                            st.success(f"Loaded: {selected_name or selected_fid} ✅")
                        except Exception as e:
                            st.error(f"Failed to load selected file: {e}")
                st.caption("To delete a file, manage it in Google Drive.")

        if following_folder and st.session_state["drive_follow_latest"]:
            # Keep watching the folder while the page is open
            watch_drive_folder(folder_url)
            st.caption(f"The folder is checked every {DRIVE_RECHECK_SECONDS // 60} minutes; a newer file loads by itself.")
    else:
        # Upload Excel File option
        uploaded_file = st.file_uploader("Upload Excel File", type=["xlsx", "xls"])
        
        # If user uploaded a file, use it. Otherwise check for local file.
        if uploaded_file is not None:
            try:
                with st.spinner(f"Loading uploaded file: {uploaded_file.name}..."):
                    st.session_state["df"] = read_excel_cached(uploaded_file.getvalue())
                st.success(f"Loaded uploaded file: {uploaded_file.name} ✅")
            except Exception as e:
                st.error(f"Error reading uploaded file: {e}")
        else:
            # Check if local file exists and load it
            local_file = 'simplefile.xlsx'
            if os.path.exists(local_file):
                try:
                    with st.spinner(f"Loading local file: {local_file}..."):
                        with open(local_file, "rb") as local_workbook:
                            st.session_state["df"] = read_excel_cached(local_workbook.read())
                    st.success(f"Loaded local file: {local_file} ✅")
                except Exception as e:
                    st.warning(f"Could not load local file: {e}")

# Rest of the code remains the same
df = st.session_state["df"]
if df is not None:
    # Normalize column names
    df.columns = [col.strip().lower().replace(" ", "_") for col in df.columns]

    # Try to detect columns with error handling
    try:
        datetime_col = [col for col in df.columns if "time" in col or "date" in col][0]
        load_col = [col for col in df.columns if "load" in col][0]
        voltage_col = [col for col in df.columns if "volt" in col][0]
        mode_col = [col for col in df.columns if "mode" in col or "status" in col][0]
    except IndexError:
        st.error("⚠️ Could not detect required columns. Please ensure your Excel file has columns containing: time/date, load, voltage, mode/status.")
        st.write("**Detected columns:**", df.columns.tolist())
        st.stop()

    df[datetime_col] = pd.to_datetime(df[datetime_col], errors='coerce')

    # Check for invalid datetime values
    if df[datetime_col].isna().all():
        st.error("⚠️ Could not parse datetime column. Please check your data format.")
        st.stop()
    
    # Check if some dates couldn't be parsed
    num_invalid = df[datetime_col].isna().sum()
    if num_invalid > 0:
        st.warning(f"⚠️ Warning: {num_invalid} rows have invalid dates and will be skipped.")
        df = df.dropna(subset=[datetime_col])

    df["date"] = df[datetime_col].dt.date
    df["hour"] = df[datetime_col].dt.hour

    
    # ===== DATE FILTER (MUST BE BEFORE SIDEBAR) =====
    # Keep date navigation and the sidebar selector on the same selected value.
    date_options = sorted(df["date"].unique(), reverse=True)
    st.session_state["date_options"] = date_options
    
    if len(date_options) == 0:
        st.error("⚠️ No valid dates found in the data.")
        st.stop()
    
    # ===== SIDEBAR =====
    # First: Calculation Method
    calc_method = st.sidebar.radio(
        "How should energy use be estimated?",
        ["Assume 5 min per row", "Use timestamps in file"],
        index=0,
        horizontal=False,
        help="Choose how much time each spreadsheet row represents. The timestamp option uses the average gap between readings."
    )
    
    # If the available dates/data window changes, jump to the newest date.
    date_signature = (tuple(date_options), len(df), str(df[datetime_col].max()))
    if st.session_state.get("date_signature") != date_signature:
        st.session_state["date_signature"] = date_signature
        st.session_state["selected_date_widget"] = date_options[0]
    elif st.session_state.get("selected_date_widget") not in date_options:
        st.session_state["selected_date_widget"] = date_options[0]

    selected_date = st.session_state["selected_date_widget"]
    date_index = date_options.index(selected_date)

    st.markdown("""
    <style>
        [data-testid="stHorizontalBlock"] h2 {
            margin-top: -13px !important;
        }
        .date-display {
            font-size: 24px;
            font-weight: 700;
            text-align: center;
            padding: 10px 0;
        }
        @media (max-width: 768px) {
            .date-display {
                font-size: 20px;
            }
        }
    </style>
    """, unsafe_allow_html=True)

    col_hdr_left, col_hdr_mid, col_hdr_right = st.columns([1, 2, 1])
    is_prev_disabled = date_index >= len(date_options) - 1
    is_next_disabled = date_index <= 0

    with col_hdr_left:
        st.button("◀ Older", key="inline_prev_date", width="stretch", disabled=is_prev_disabled, on_click=move_selected_date, args=(1,))
        if is_prev_disabled:
            st.caption("No older dates available")
    with col_hdr_mid:
        st.header(f"Selected date: {selected_date} | Day {date_index + 1} of {len(date_options)}")
    with col_hdr_right:
        st.button("Newer ▶", key="inline_next_date", width="stretch", disabled=is_next_disabled, on_click=move_selected_date, args=(-1,))
        if is_next_disabled:
            st.caption("No newer dates available")

    selected_date = st.sidebar.selectbox(
        "Select Date",
        date_options,
        key="selected_date_widget"
    )
    st.sidebar.caption(f"Available dates: {len(date_options)}")
    with st.sidebar.expander("📅 All Available Dates", expanded=False):
        st.write(date_options)
    
    # Energy calculation function
    def calculate_daily_energy(df, datetime_col, calc_method):
        df_calc = df.copy()
        df_calc = df_calc.fillna(0)
        
        if calc_method == "Assume 5 min per row":
            time_per_row_hours = 5 / 60  # 0.0833 hours
            st.sidebar.caption("Energy estimate: each row counts as 5 minutes.")
        else:
            df_calc = df_calc.sort_values(datetime_col)
            time_diffs = df_calc[datetime_col].diff().dropna()
            
            if len(time_diffs) > 0:
                avg_minutes = time_diffs.mean().total_seconds() / 60
                time_per_row_hours = avg_minutes / 60
                st.sidebar.caption(f"Energy estimate: about {avg_minutes:.1f} minutes per reading, based on timestamps.")
            else:
                time_per_row_hours = 5 / 60
                st.sidebar.caption("Timestamps unavailable; using 5 minutes per row.")
        
        # Energy (kWh) = Power (W) × time_per_row_hours / 1000
        df_calc['solar_kwh'] = df_calc['pv_input_power_1'] * time_per_row_hours / 1000
        df_calc['utility_kwh'] = df_calc['grid_power_input_active_total'] * time_per_row_hours / 1000
        df_calc['load_kwh'] = df_calc['ac_output_active_power_total'] * time_per_row_hours / 1000
        
        # Battery energy calculation:
        # When pv_input_power_1 = 0 AND grid_power_input_active_total = 0 AND ac_output_active_power_total > 0
        # Then load is running from battery
        df_calc['battery_kwh'] = 0.0
        battery_condition = (
            (df_calc['pv_input_power_1'] == 0) & 
            (df_calc['grid_power_input_active_total'] == 0) & 
            (df_calc['ac_output_active_power_total'] > 0)
        )
        df_calc.loc[battery_condition, 'battery_kwh'] = df_calc.loc[battery_condition, 'ac_output_active_power_total'] * time_per_row_hours / 1000
        
        total_solar_kwh = df_calc['solar_kwh'].sum()
        
        # Group by date
        daily = df_calc.groupby('date').agg({
            'solar_kwh': 'sum',
            'utility_kwh': 'sum', 
            'load_kwh': 'sum',
            'battery_kwh': 'sum'
        }).reset_index()
        
        # Count records per day
        record_counts = df_calc.groupby('date').size().reset_index(name='total_records')
        daily = daily.merge(record_counts, on='date')
        
        return daily

    # Calculate daily energy
    daily_energy = calculate_daily_energy(df, datetime_col, calc_method)
    
    # Format the dataframe for better display
    daily_display = daily_energy.copy()
    daily_display['solar_kwh'] = daily_display['solar_kwh'].round(2)
    daily_display['utility_kwh'] = daily_display['utility_kwh'].round(2)
    daily_display['load_kwh'] = daily_display['load_kwh'].round(2)
    daily_display['battery_kwh'] = daily_display['battery_kwh'].round(2)
    
    # Rename columns for better display
    daily_display.columns = ['Date', 'Solar (kWh)', 'Grid (kWh)', 'Load (kWh)', 'Battery (kWh)', 'Records']

    # ===== BREAKDOWN SECTION (DIRECT DISPLAY - BEFORE DAILY ENERGY CHART) =====
    selected_day_data = daily_energy[daily_energy['date'] == selected_date]
    if len(selected_day_data) > 0:
        selected_day = selected_day_data.iloc[0]
        
        # Calculate total load: solar + grid + battery (battery is already included in load_kwh)
        # We need to show: Total Load = Load running from Grid + Load running from Battery
        # But load_kwh includes battery portion, so we need to show breakdown properly
        
        # Total main = Grid portion of load only (Grid consumed directly by load)
        # Backup = Battery portion (from load_kwh when running on battery)
        # Total = Main + Backup
        
        # Grid portion of load = total load - battery portion
        grid_portion_load = selected_day['load_kwh'] - selected_day['battery_kwh']
        
        st.caption("Energy is in kWh. Solar and grid show energy supplied; home use shows energy consumed.")
        col_a, col_b, col_c, col_d, col_e = st.columns(5)
        col_a.metric("☀️ Solar energy", f"{selected_day['solar_kwh']:.2f} kWh", help="Estimated energy received from solar panels during this day.")
        col_b.metric("⚡ Grid energy", f"{selected_day['utility_kwh']:.2f} kWh", help="Estimated energy received from the electricity grid during this day.")
        col_c.metric("🔋 Battery energy", f"{selected_day['battery_kwh']:.2f} kWh", help="Estimated load energy supplied by the battery.")
        col_d.metric("🏠 Home energy use", f"{selected_day['load_kwh']:.2f} kWh", help="Estimated energy used by the connected load during this day.")
        
        # Total = Solar + Grid + Battery (all power sources combined)
        total_all = selected_day['solar_kwh'] + selected_day['utility_kwh'] + selected_day['battery_kwh']
        col_e.metric("⚡ Source energy total", f"{total_all:.2f} kWh", help="Solar + grid + battery energy. Battery energy may overlap with the load figure.")
        
        # Calculate percentages - now including battery (round to 2 decimals)
        source_df = pd.DataFrame({
            'Source': ['☀️ Solar', '⚡ Grid', '🔋 Battery'],
            'Energy (kWh)': [round(selected_day['solar_kwh'], 2), round(selected_day['utility_kwh'], 2), round(selected_day['battery_kwh'], 2)]
        })

        fig_pie = px.pie(source_df, values='Energy (kWh)', names='Source',
                       title="Energy Sources",
                       color_discrete_sequence=['#FFD700', '#1E90FF', '#00CC96'],
                       category_orders={'Source': ['☀️ Solar', '⚡ Grid', '🔋 Battery']})
        fig_pie.update_traces(textposition='inside', textinfo='percent+label')
        fig_pie.update_layout(hoverlabel=dict(
            namelength=0,
            font_size=14
        ))
        # Update hovertemplate to show formatted values
        fig_pie.update_traces(
            hovertemplate='<b>%{label}</b><br>%{percent}<br>%{value:.2f} kWh', 
            texttemplate='<b>%{label}</b><br>%{value:.2f} kWh<br>%{percent}'
        )
        fig_pie.update_layout(dragmode=False)
        # Make chart responsive for mobile
        st.plotly_chart(fig_pie, width="stretch", theme=None, config={
            'responsive': True,
            'displayModeBar': False,
            'scrollZoom': False,
            'doubleClick': 'reset',
            'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
        })

    # Show the selected day's battery voltage directly after the energy-source chart.
    battery_voltage_col = next(
        (column for column in df.columns if "battery_voltage" in column.lower()),
        None,
    )
    if battery_voltage_col:
        battery_day = df.loc[df["date"] == selected_date].sort_values(datetime_col)
        if not battery_day.empty:
            fig_battery_voltage = px.line(
                battery_day,
                x=datetime_col,
                y=battery_voltage_col,
                title="Battery Voltage Throughout the Day",
                markers=True,
                labels={battery_voltage_col: "Battery voltage (V)", datetime_col: "Time"},
            )
            fig_battery_voltage.update_traces(
                hovertemplate="Time: %{x}<br>Battery voltage: %{y:.2f} V<extra></extra>"
            )
            fig_battery_voltage.update_layout(dragmode=False)
            st.plotly_chart(
                fig_battery_voltage,
                width="stretch",
                theme=None,
                config={"responsive": True, "displayModeBar": False, "scrollZoom": False},
            )
    
    # ===== DAILY ENERGY CHART (NO EXPANDER - DIRECT DISPLAY) =====
    # Prepare data for custom hover - show all 4 values for the hovered date
    # Rename columns to friendly names for display
    daily_energy_display = daily_energy.rename(columns={
        'solar_kwh': '☀️ Solar',
        'utility_kwh': '⚡ Grid',
        'load_kwh': '🏠 Load',
        'battery_kwh': '🔋 Battery'
    })
    daily_energy_sorted = daily_energy_display.sort_values('date').reset_index(drop=True)
    
    # Get all energy values for each date using friendly column names
    solar_vals = daily_energy_sorted['☀️ Solar'].values
    grid_vals = daily_energy_sorted['⚡ Grid'].values
    load_vals = daily_energy_sorted['🏠 Load'].values
    battery_vals = daily_energy_sorted['🔋 Battery'].values
    dates = daily_energy_sorted['date'].values
    
    # Calculate total for each date (Solar + Grid + Battery = all sources)
    total_vals = solar_vals + grid_vals + battery_vals
    
    # Prepare customdata - each trace needs all 4 values for each date point
    # Format: [solar, grid, load, battery, total]
    customdata_all = []
    for i in range(len(dates)):
        customdata_all.append([
            round(solar_vals[i], 2),
            round(grid_vals[i], 2),
            round(load_vals[i], 2),
            round(battery_vals[i], 2),
            round(total_vals[i], 2)
        ])
    
    # Keep simple labels for the non-hovered series in the tooltip.
    energy_labels = ["Solar", "Grid", "Load", "Battery"]
    # Create the bar chart with friendly column names
    fig_energy = px.bar(
        daily_energy_sorted, x='date', 
        y=['☀️ Solar', '⚡ Grid', '🏠 Load', '🔋 Battery'],
        title="Daily Energy by Source and Home Use",
        barmode='group',
        labels={'date': 'Date', 'value': 'Energy (kWh)', 'variable': 'Source or use'},
        color_discrete_map={
            '☀️ Solar': '#FFD700',
            '⚡ Grid': '#1E90FF',
            '🏠 Load': '#FF6347',
            '🔋 Battery': '#00CC96'
        }
    )
    
    # Identify the bar under the pointer and show its own value first.
    fig_energy.update_traces(customdata=customdata_all)
    for current_index, trace in enumerate(fig_energy.data):
        hover_lines = [
            "<b>Date: %{x}</b>",
            f"<b>{trace.name}: %{{y:.2f}} kWh</b>",
        ]
        for index, label in enumerate(energy_labels):
            if index != current_index:
                hover_lines.append(f"{label}: %{{customdata[{index}]:.2f}} kWh")
        hover_lines.append("Total source energy: %{customdata[4]:.2f} kWh")
        trace.hovertemplate = "<br>".join(hover_lines) + "<extra></extra>"
    fig_energy.update_layout(
        yaxis_title="Energy (kWh)",
        hovermode="closest",
        hoverdistance=15,
        dragmode=False
    )
    # Make chart responsive for mobile
    # ===== ANALYSIS FOR SELECTED DATE (START) =====
    day_df = df[df["date"] == selected_date]

    if len(day_df) == 0:
        st.warning("No data available for the selected date.")
        st.stop()

    # Option to view load as hourly average or row-wise
    load_view_mode = st.radio("Show home power as:", ["Hourly average", "Each reading"], horizontal=True, index=1)
    
    # Sort data by datetime for row-wise view
    day_df_sorted_load = day_df.sort_values(datetime_col).reset_index(drop=True)
    
    # Find work_mode column for hover display
    work_mode_col_load = None
    for col in day_df_sorted_load.columns:
        if 'work_mode' in col.lower():
            work_mode_col_load = col
            break
    
    # Get display_cols for hover (need to get numeric cols first)
    numeric_cols_for_load = day_df_sorted_load.select_dtypes(include=[np.number]).columns.tolist()
    
    # Key params for hover - include load_col
    key_params_load = [
        'ac_output_active_power_total',
        'ac_output_load_r',
        'ac_output_load_total',
        'pv_input_power_1',
        'discharging_current',
        'grid_power_input_active_total',
        'battery_voltage',
        load_col
    ]
    
    # Filter columns - also include load_col
    display_cols_load = []
    for col in numeric_cols_for_load:
        col_lower = col.lower()
        if col_lower in key_params_load:
            display_cols_load.append(col)
        if col == load_col and col not in display_cols_load:
            display_cols_load.append(col)
    
    if not display_cols_load:
        display_cols_load = numeric_cols_for_load[:7]
    
    # Custom labels - include load_col
    custom_labels_load = {
        'ac_output_active_power_total': 'AC Output Power (W)',
        'ac_output_load_r': 'Load R (%)',
        'ac_output_load_total': 'Load Total (%)',
        'pv_input_power_1': 'PV Input Power (W)',
        'discharging_current': 'Discharge (Amp)',
        'grid_power_input_active_total': 'Grid Power Input (W)',
        'battery_voltage': 'Battery (V)',
        load_col: 'Load Output %'
    }
    
    # Hourly Load
    if load_view_mode == "Hourly average":
        hourly_load = day_df.groupby("hour")[load_col].mean().reset_index()
        fig_load = px.line(hourly_load, x="hour", y=load_col, markers=True, title="Average home power use by hour")
    else:
        # Row-wise view - show every data point sorted by time with hover
        row_load = day_df_sorted_load[[datetime_col, load_col]].copy()
        fig_load = px.line(day_df_sorted_load, x=datetime_col, y=load_col, markers=True, title="Home power use at every reading")
        fig_load.update_layout(xaxis_title="Time", yaxis_title="Home load (%)")
        
        # Build custom hover with key params for row-wise view
        load_hover = f"<b>Load %</b>: %{{y:.2f}}<br>"
        for i, col in enumerate(display_cols_load):
            friendly = custom_labels_load.get(col, col)
            load_hover += f"<b>{friendly}</b>: %{{customdata[{i}]}}<br>"
        
        if work_mode_col_load:
            load_hover += f"<b>Work Mode</b>: %{{customdata[{len(display_cols_load)}]}}<br>"
        load_hover += f"<b>Time</b>: %{{x}}"
        
        # Prepare customdata
        load_customdata = build_hover_customdata(day_df_sorted_load, display_cols_load, work_mode_col_load)
        
        fig_load.update_traces(hovertemplate=load_hover, customdata=load_customdata)
        fig_load.update_layout(hovermode='closest', hoverdistance=-1, dragmode=False)
    
    # Make chart responsive for mobile
    st.plotly_chart(fig_load, width="stretch", theme=None, config={
        'responsive': True,
        'displayModeBar': False,
        'scrollZoom': False,
        'doubleClick': 'reset',
        'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
    })
    
    # Find numeric columns - needed for both voltage and power charts
    numeric_cols = day_df.select_dtypes(include=[np.number]).columns.tolist()
    numeric_cols = [c for c in numeric_cols if c not in ['hour', 'time_diff', 'mode_numeric', 'mode_change', 'period_id']]
    
    # Key parameters to show in hover
    key_params = [
        'ac_output_active_power_total',
        'ac_output_load_r',
        'ac_output_load_total',
        'pv_input_power_1',
        'discharging_current',
        'grid_power_input_active_total',
        'work_mode',
        'battery_voltage',
        load_col
    ]
    
    # Custom display names for hover
    custom_labels = {
        'ac_output_active_power_total': 'AC Output Active Power Total (W)',
        'ac_output_load_r': 'AC Output Load R (%)',
        'ac_output_load_total': 'AC Output Load Total (%)',
        'pv_input_power_1': 'PV Input Power (W)',
        'discharging_current': 'Discharging (Amp)',
        'grid_power_input_active_total': 'Grid Power Input (W)',
        'work_mode': 'Work Mode',
        'battery_voltage': 'Battery Voltage (V)',
        load_col: 'Load Output %'
    }
    
    # Filter numeric columns
    display_cols = []
    for col in numeric_cols:
        col_lower = col.lower()
        if col_lower in key_params:
            display_cols.append(col)
        if col == load_col and col not in display_cols:
            display_cols.append(col)
    
    # Also check for work_mode in all columns
    work_mode_col = None
    for col in day_df.columns:
        if 'work_mode' in col.lower():
            work_mode_col = col
            break
    
    # If no exact matches, try partial match
    if not display_cols:
        for col in numeric_cols:
            col_lower = col.lower()
            if any(p.replace('_', '') in col_lower.replace('_', '') for p in key_params):
                display_cols.append(col)
    
    # If still no columns, use first 7
    if not display_cols:
        display_cols = numeric_cols[:7]
    
    # Prepare sorted data
    day_df_sorted = day_df.sort_values(datetime_col).reset_index(drop=True).copy()
    
    # Find work_mode column for hover display
    work_mode_col = None
    for col in day_df_sorted.columns:
        if 'work_mode' in col.lower():
            work_mode_col = col
            break
    
    # Grid Voltage Graph (DIRECT DISPLAY - NO EXPANDER)
    # Create voltage chart with custom hover (like Load Output chart)
    fig_voltage = px.line(day_df_sorted, x=datetime_col, y=voltage_col,
                         title="Grid Voltage Trend",
                         markers=True)
    
    # Build custom hover with key params - voltage value first, then others
    voltage_hover = f"<b>Grid Voltage</b>: %{{y:.2f}} V<br>"
    
    # Add other columns to hover (excluding voltage_col and datetime_col)
    hover_cols_for_voltage = []
    for col in display_cols:
        if col.lower() != voltage_col.lower() and col not in [datetime_col, 'date', 'hour']:
            hover_cols_for_voltage.append(col)
    
    for i, col in enumerate(hover_cols_for_voltage):
        friendly = custom_labels.get(col, col)
        voltage_hover += f"<b>{friendly}</b>: %{{customdata[{i}]}}<br>"
    
    if work_mode_col:
        voltage_hover += f"<b>Work Mode</b>: %{{customdata[{len(hover_cols_for_voltage)}]}}<br>"
    voltage_hover += f"<b>Time</b>: %{{x}}"
    
    # Prepare customdata
    voltage_customdata = build_hover_customdata(day_df_sorted, hover_cols_for_voltage, work_mode_col)
    
    fig_voltage.update_traces(hovertemplate=voltage_hover, customdata=voltage_customdata)
    fig_voltage.update_layout(hovermode='closest', hoverdistance=-1, dragmode=False)
    
    # Make chart responsive for mobile
    st.plotly_chart(fig_voltage, width="stretch", theme=None, config={
        'responsive': True,
        'displayModeBar': False,
        'scrollZoom': False,
        'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
    })
    
    # AC Output Active Power Total (DIRECT DISPLAY - NO EXPANDER)
    main_col = None
    for col in display_cols:
        col_lower = col.lower()
        if 'ac_output_active_power_total' in col_lower:
            main_col = col
            break
    if main_col is None and display_cols:
        main_col = display_cols[0]
    
    # Create AC Output chart with custom hover (like Grid Voltage chart)
    fig_main = px.line(day_df_sorted, x=datetime_col, y=main_col,
                       title="AC Output Active Power Total (W)",
                       markers=True)
    
    # Build custom hover with key params - AC Output value first, then others
    ac_hover = f"<b>AC Output Power</b>: %{{y:.2f}} W<br>"
    
    # Add other columns to hover (excluding main_col and datetime_col)
    hover_cols_for_ac = []
    for col in display_cols:
        col_lower = col.lower() if isinstance(col, str) else ''
        main_col_lower = main_col.lower() if isinstance(main_col, str) else ''
        if col_lower != main_col_lower and col not in [datetime_col, 'date', 'hour']:
            hover_cols_for_ac.append(col)
    
    for i, col in enumerate(hover_cols_for_ac):
        friendly = custom_labels.get(col, col)
        ac_hover += f"<b>{friendly}</b>: %{{customdata[{i}]}}<br>"
    
    if work_mode_col:
        ac_hover += f"<b>Work Mode</b>: %{{customdata[{len(hover_cols_for_ac)}]}}<br>"
    ac_hover += f"<b>Time</b>: %{{x}}"
    
    # Prepare customdata
    ac_customdata = build_hover_customdata(day_df_sorted, hover_cols_for_ac, work_mode_col)
    
    fig_main.update_traces(hovertemplate=ac_hover, customdata=ac_customdata)
    fig_main.update_layout(hovermode='closest', hoverdistance=-1, dragmode=False)
    
    # Make chart responsive for mobile
    st.plotly_chart(fig_main, width="stretch", theme=None, config={
        'responsive': True,
        'displayModeBar': False,
        'scrollZoom': False,
        'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
    })

    # Solar Mode vs Grid Mode vs Battery Mode - Based on power values (DIRECT DISPLAY - NO EXPANDER)
    # Calculate mode times based on power values
    day_df[mode_col] = day_df[mode_col].astype(str)
    day_df = day_df.sort_values(datetime_col).reset_index(drop=True)
    
    # Get actual time span from first to last record in the day (more accurate)
    day_start = day_df[datetime_col].min()
    day_end = day_df[datetime_col].max()
    if pd.notna(day_start) and pd.notna(day_end):
        actual_time_span_hours = (day_end - day_start).total_seconds() / 3600
    else:
        actual_time_span_hours = 0
    
    # Get time interval for calculation
    if calc_method == "Fixed 5 Minutes":
        time_per_row_hours = 5 / 60
    else:
        full_df_sorted = df.sort_values(datetime_col)
        time_diffs = full_df_sorted[datetime_col].diff().dropna()
        if len(time_diffs) > 0:
            avg_minutes = time_diffs.mean().total_seconds() / 60
            time_per_row_hours = avg_minutes / 60
            st.sidebar.write(f"**Auto-detected interval:** {avg_minutes:.2f} min per row")
        else:
            time_per_row_hours = 5 / 60
    
    # Define modes based on power values:
    grid_records = day_df[day_df['grid_power_input_active_total'] > 0]
    solar_records = day_df[(day_df['grid_power_input_active_total'] == 0) & (day_df['pv_input_power_1'] > 0)]
    battery_records = day_df[(day_df['grid_power_input_active_total'] == 0) & 
                             (day_df['pv_input_power_1'] == 0) & 
                             (day_df['ac_output_active_power_total'] > 0)]
    
    # Calculate time for each mode using time interval per row (more accurate)
    grid_time_hours = len(grid_records) * time_per_row_hours
    solar_time_hours = len(solar_records) * time_per_row_hours
    battery_time_hours = len(battery_records) * time_per_row_hours
    
    # Total records in selected day
    total_records = len(day_df)
    actual_mode_total = grid_time_hours + solar_time_hours + battery_time_hours
    
    st.sidebar.write(f"**Actual time span:** {int(actual_time_span_hours)}h {int((actual_time_span_hours % 1) * 60)}min")
    st.sidebar.write(f"**Records in day:** {total_records}")
    st.sidebar.write(f"**Grid:** {len(grid_records)} records → {int(grid_time_hours)}h {int((grid_time_hours % 1) * 60)}min")
    st.sidebar.write(f"**Solar:** {len(solar_records)} records → {int(solar_time_hours)}h {int((solar_time_hours % 1) * 60)}min")
    st.sidebar.write(f"**Battery:** {len(battery_records)} records → {int(battery_time_hours)}h {int((battery_time_hours % 1) * 60)}min")
    st.sidebar.write(f"**Mode Total:** {int(actual_mode_total)}h {int((actual_mode_total % 1) * 60)}min")
    
    mode_data = pd.DataFrame({
        'Mode': ['☀️ Solar', '⚡ Grid', '🔋 Battery'],
        'Hours': [solar_time_hours, grid_time_hours, battery_time_hours],
        'Hours_Display': [f"{int(solar_time_hours)}h {int(round((solar_time_hours % 1) * 60))}m", f"{int(grid_time_hours)}h {int(round((grid_time_hours % 1) * 60))}m", f"{int(battery_time_hours)}h {int(round((battery_time_hours % 1) * 60))}m"],
        'Records': [len(solar_records), len(grid_records), len(battery_records)]
    })
    fig_mode = px.bar(mode_data, x='Mode', y='Hours', title="Hours Spent on Solar, Grid and Battery", color='Mode',
                      color_discrete_map={'☀️ Solar': '#FFD700', '⚡ Grid': '#1E90FF', '🔋 Battery': '#00CC96'})
    fig_mode.update_layout(yaxis_title="Hours", dragmode=False)
    
    # Set text for each bar individually
    for i, trace in enumerate(fig_mode.data):
        trace.text = [mode_data['Hours_Display'].iloc[i]]
        trace.textposition = 'outside'
        trace.hovertemplate = f'<b>{mode_data["Mode"].iloc[i]}</b><br>Time: {mode_data["Hours_Display"].iloc[i]}<br>Records: {mode_data["Records"].iloc[i]}<extra></extra>'
    
    # Make chart responsive for mobile
    st.plotly_chart(fig_mode, width="stretch", theme=None, config={
        'responsive': True,
        'displayModeBar': False,
        'scrollZoom': False,
        'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
    })

    # Render after the selected-day mode chart, as requested.
    st.plotly_chart(fig_energy, width="stretch", theme=None, config={
        'responsive': True,
        'displayModeBar': False,
        'scrollZoom': False,
        'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
    })
    
    st.caption("Estimated time spent using each power source, based on the readings in your file.")
    col1, col2, col3 = st.columns(3)
    col1.metric("☀️ Solar power time", f"{int(solar_time_hours)}h {int((solar_time_hours % 1) * 60)}m", help="Estimated time the inverter was using solar power.")
    col2.metric("⚡ Grid power time", f"{int(grid_time_hours)}h {int((grid_time_hours % 1) * 60)}m", help="Estimated time the inverter was using grid power.")
    col3.metric("🔋 Battery power time", f"{int(battery_time_hours)}h {int((battery_time_hours % 1) * 60)}m", help="Estimated time the load was being supplied by the battery.")

    # ===== BATTERY CHARGING ANALYSIS - Solar vs Grid =====
    st.subheader("🔋 Battery Charging")
    
    day_df_charge = day_df.sort_values(datetime_col).reset_index(drop=True).copy()
    
    charging_current_col = None
    for col in day_df_charge.columns:
        if 'charging_current' in col.lower():
            charging_current_col = col
            break
    
    battery_voltage_col = None
    for col in day_df_charge.columns:
        if 'battery_voltage' in col.lower():
            battery_voltage_col = col
            break
    
    if battery_voltage_col:
        day_df_charge['battery_voltage_diff'] = day_df_charge[battery_voltage_col].diff()
        
        def classify_charging_source(row):
            solar = row.get('pv_input_power_1', 0) or 0
            grid = row.get('grid_power_input_active_total', 0) or 0
            voltage_diff = row.get('battery_voltage_diff', 0) or 0
            
            if charging_current_col:
                charging_current = row.get(charging_current_col, 0) or 0
                if charging_current > 0 and solar > 0:
                    return 'solar_charging'
                elif charging_current > 0 and grid > 0:
                    return 'grid_charging'
                elif charging_current > 0 and solar == 0 and grid == 0:
                    return 'other_charging'
                else:
                    return 'not_charging'
            else:
                if voltage_diff > 0.1 and solar > 0:
                    return 'solar_charging'
                elif voltage_diff > 0.1 and grid > 0:
                    return 'grid_charging'
                elif voltage_diff > 0.1:
                    return 'other_charging'
                else:
                    return 'not_charging'
        
        solar_v = _reading_or_zero(day_df_charge, 'pv_input_power_1')
        grid_v = _reading_or_zero(day_df_charge, 'grid_power_input_active_total')
        if charging_current_col:
            current_v = _reading_or_zero(day_df_charge, charging_current_col)
            if solar_v is None or grid_v is None or current_v is None:
                charge_conditions = None
            else:
                charging = current_v > 0
                charge_conditions = [charging & (solar_v > 0), charging & (grid_v > 0),
                                     charging & (solar_v == 0) & (grid_v == 0)]
        else:
            diff_v = _reading_or_zero(day_df_charge, 'battery_voltage_diff')
            if solar_v is None or grid_v is None or diff_v is None:
                charge_conditions = None
            else:
                rising = diff_v > 0.1
                charge_conditions = [rising & (solar_v > 0), rising & (grid_v > 0), rising]
        day_df_charge['charging_source'] = classify_rows(
            day_df_charge, charge_conditions,
            ['solar_charging', 'grid_charging', 'other_charging'], 'not_charging',
            classify_charging_source)
        
        solar_charge_records = day_df_charge[day_df_charge['charging_source'] == 'solar_charging']
        grid_charge_records = day_df_charge[day_df_charge['charging_source'] == 'grid_charging']
        other_charge_records = day_df_charge[day_df_charge['charging_source'] == 'other_charging']
        
        solar_charge_time = len(solar_charge_records) * time_per_row_hours
        grid_charge_time = len(grid_charge_records) * time_per_row_hours
        
        st.markdown("### 🔌 Charging Time by Source")
        
        col_charge1, col_charge2, col_charge3 = st.columns(3)
        col_charge1.metric("☀️ Solar Charging Time", f"{int(solar_charge_time)}h {int((solar_charge_time % 1) * 60)}m")
        col_charge2.metric("⚡ Grid Charging Time", f"{int(grid_charge_time)}h {int((grid_charge_time % 1) * 60)}m")
        
        total_charge_records = len(solar_charge_records) + len(grid_charge_records) + len(other_charge_records)
        col_charge3.metric("📊 Total Charging Records", f"{total_charge_records}")
        
        charge_mode_data = pd.DataFrame({
            'Source': ['☀️ Solar', '⚡ Grid', '❓ Other'],
            'Hours': [solar_charge_time, grid_charge_time, len(other_charge_records) * time_per_row_hours],
            'Records': [len(solar_charge_records), len(grid_charge_records), len(other_charge_records)]
        })
        
        fig_charge_mode = px.bar(
            charge_mode_data, x='Source', y='Hours', 
            title="🔋 Battery Charging Time by Source",
            color='Source',
            color_discrete_map={'☀️ Solar': '#FFD700', '⚡ Grid': '#1E90FF', '❓ Other': '#888888'}
        )
        fig_charge_mode.update_layout(yaxis_title="Hours", dragmode=False)
        st.plotly_chart(fig_charge_mode, width="stretch", theme=None, config={
            'responsive': True,
            'displayModeBar': False,
            'scrollZoom': False,
            'doubleClick': 'reset',
            'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
        })
        
        if len(solar_charge_records) > 0 or len(grid_charge_records) > 0:
            if len(solar_charge_records) > 0:
                solar_charge_kwh = solar_charge_records['pv_input_power_1'].sum() * time_per_row_hours / 1000
            else:
                solar_charge_kwh = 0
                
            if len(grid_charge_records) > 0:
                grid_charge_kwh = grid_charge_records['grid_power_input_active_total'].sum() * time_per_row_hours / 1000
            else:
                grid_charge_kwh = 0
            
            st.markdown("### ⚡ Energy Used to Charge the Battery")
            
            col_en1, col_en2 = st.columns(2)
            col_en1.metric("☀️ Solar Energy to Battery", f"{solar_charge_kwh:.2f} kWh")
            col_en2.metric("⚡ Grid Energy to Battery", f"{grid_charge_kwh:.2f} kWh")
            
            charge_energy_data = pd.DataFrame({
                'Source': ['☀️ Solar', '⚡ Grid'],
                'Energy (kWh)': [solar_charge_kwh, grid_charge_kwh]
            })
            
            fig_charge_energy = px.pie(
                charge_energy_data, values='Energy (kWh)', names='Source',
                title="Battery Charging Energy Distribution",
                color_discrete_sequence=['#1E90FF', '#FFD700']
            )
            fig_charge_energy.update_traces(textposition='inside', textinfo='percent+label')
            fig_charge_energy.update_layout(dragmode=False)
            st.plotly_chart(fig_charge_energy, width="stretch", theme=None, config={
                'responsive': True,
                'displayModeBar': False,
                'scrollZoom': False,
                'doubleClick': 'reset',
                'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
            })
        
        
   
    # ===== DUAL SUPPLY ANALYSIS - Solar + Grid Load Distribution =====
    st.subheader("⚡ When Solar and Grid Run Together")
    
    day_df_timeline = day_df.sort_values(datetime_col).reset_index(drop=True)
    day_df_dual = day_df_timeline.copy()
    
    def format_duration(hours):
        h = int(hours)
        m = int((hours % 1) * 60)
        return f"{h}h {m}m"
    
    def format_time(dt):
        return dt.strftime('%H:%M')
    
    def classify_power_source(row):
        solar = row.get('pv_input_power_1', 0) or 0
        grid = row.get('grid_power_input_active_total', 0) or 0
        load = row.get('ac_output_active_power_total', 0) or 0
        
        if load == 0:
            return 'idle'
        elif solar > 0 and grid > 0:
            return 'solar_grid'
        elif solar > 0 and grid == 0:
            return 'solar_only'
        elif grid > 0 and solar == 0:
            return 'grid_only'
        elif solar == 0 and grid == 0 and load > 0:
            return 'battery_only'
        else:
            return 'other'
    
    solar_v = _reading_or_zero(day_df_dual, 'pv_input_power_1')
    grid_v = _reading_or_zero(day_df_dual, 'grid_power_input_active_total')
    load_v = _reading_or_zero(day_df_dual, 'ac_output_active_power_total')
    if solar_v is None or grid_v is None or load_v is None:
        source_conditions = None
    else:
        source_conditions = [
            load_v == 0,
            (solar_v > 0) & (grid_v > 0),
            (solar_v > 0) & (grid_v == 0),
            (grid_v > 0) & (solar_v == 0),
            (solar_v == 0) & (grid_v == 0) & (load_v > 0),
        ]
    day_df_dual['power_source'] = classify_rows(
        day_df_dual, source_conditions,
        ['idle', 'solar_grid', 'solar_only', 'grid_only', 'battery_only'], 'other',
        classify_power_source)
    
    dual_records = day_df_dual[day_df_dual['power_source'] == 'solar_grid']
    solar_only_records = day_df_dual[day_df_dual['power_source'] == 'solar_only']
    grid_only_records = day_df_dual[day_df_dual['power_source'] == 'grid_only']
    battery_only_records = day_df_dual[day_df_dual['power_source'] == 'battery_only']
    
    dual_time = len(dual_records) * time_per_row_hours
    solar_only_time = len(solar_only_records) * time_per_row_hours
    grid_only_time = len(grid_only_records) * time_per_row_hours
    battery_only_time = len(battery_only_records) * time_per_row_hours
    
    dual_load_kwh = (dual_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000) if len(dual_records) > 0 else 0
    solar_only_load_kwh = (solar_only_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000) if len(solar_only_records) > 0 else 0
    grid_only_load_kwh = (grid_only_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000) if len(grid_only_records) > 0 else 0
    battery_only_load_kwh = (battery_only_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000) if len(battery_only_records) > 0 else 0
    
    solar_contribution_kwh = (dual_records['pv_input_power_1'].sum() * time_per_row_hours / 1000) if len(dual_records) > 0 else 0
    grid_contribution_kwh = (dual_records['grid_power_input_active_total'].sum() * time_per_row_hours / 1000) if len(dual_records) > 0 else 0
    
    st.markdown("### 📊 Time by Power Source Combination")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("☀️⚡ Solar+Grid", f"{format_duration(dual_time)}")
    col2.metric("☀️ Solar Only", f"{format_duration(solar_only_time)}")
    col3.metric("⚡ Grid Only", f"{format_duration(grid_only_time)}")
    col4.metric("🔋 Battery Only", f"{format_duration(battery_only_time)}")
    
    if len(dual_records) > 0:
        dual_sorted = dual_records.sort_values(datetime_col).reset_index(drop=True)
        
        dual_periods = []
        if len(dual_sorted) > 0:
            start_time = dual_sorted.iloc[0][datetime_col]
            prev_time = start_time
            
            for i in range(1, len(dual_sorted)):
                current_time = dual_sorted.iloc[i][datetime_col]
                time_diff_minutes = (current_time - prev_time).total_seconds() / 60
                
                if time_diff_minutes > (time_per_row_hours * 60 * 1.5):
                    end_time = dual_sorted.iloc[i-1][datetime_col]
                    period_records = dual_sorted[(dual_sorted[datetime_col] >= start_time) & (dual_sorted[datetime_col] <= end_time)]
                    period_load_kwh = period_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000
                    period_solar_kwh = period_records['pv_input_power_1'].sum() * time_per_row_hours / 1000
                    period_grid_kwh = period_records['grid_power_input_active_total'].sum() * time_per_row_hours / 1000
                    
                    avg_solar_power = period_records['pv_input_power_1'].mean()
                    avg_grid_power = period_records['grid_power_input_active_total'].mean()
                    avg_load_power = period_records['ac_output_active_power_total'].mean()
                    
                    duration_hours = (end_time - start_time).total_seconds() / 3600
                    dual_periods.append({
                        'start': start_time,
                        'end': end_time,
                        'duration_hours': duration_hours,
                        'load_kwh': period_load_kwh,
                        'solar_kwh': period_solar_kwh,
                        'grid_kwh': period_grid_kwh,
                        'avg_solar': avg_solar_power,
                        'avg_grid': avg_grid_power,
                        'avg_load': avg_load_power
                    })
                    start_time = current_time
                
                prev_time = current_time
            
            if len(dual_sorted) > 0:
                end_time = dual_sorted.iloc[-1][datetime_col]
                period_records = dual_sorted[(dual_sorted[datetime_col] >= start_time) & (dual_sorted[datetime_col] <= end_time)]
                period_load_kwh = period_records['ac_output_active_power_total'].sum() * time_per_row_hours / 1000
                period_solar_kwh = period_records['pv_input_power_1'].sum() * time_per_row_hours / 1000
                period_grid_kwh = period_records['grid_power_input_active_total'].sum() * time_per_row_hours / 1000
                
                avg_solar_power = period_records['pv_input_power_1'].mean()
                avg_grid_power = period_records['grid_power_input_active_total'].mean()
                avg_load_power = period_records['ac_output_active_power_total'].mean()
                
                duration_hours = (end_time - start_time).total_seconds() / 3600
                dual_periods.append({
                    'start': start_time,
                    'end': end_time,
                    'duration_hours': duration_hours,
                    'load_kwh': period_load_kwh,
                    'solar_kwh': period_solar_kwh,
                    'grid_kwh': period_grid_kwh,
                    'avg_solar': avg_solar_power,
                    'avg_grid': avg_grid_power,
                    'avg_load': avg_load_power
                })
        
        if dual_periods and len(dual_periods) > 0:
            st.markdown("### 📊 Dual Supply - Load Breakdown Chart")
            
            chart_data = []
            for i, p in enumerate(dual_periods):
                solar_gen = p['solar_kwh']
                grid_draw = p['grid_kwh']
                load = p['load_kwh']
                
                solar_to_load = min(solar_gen, load)
                remaining_load = load - solar_to_load
                grid_to_load = min(grid_draw, remaining_load)
                battery_to_load = remaining_load - grid_to_load
                
                period_start = p['start']
                period_end = p['end']
                
                period_charge = day_df_charge[(day_df_charge[datetime_col] >= period_start) & (day_df_charge[datetime_col] <= period_end)]
                solar_charge_in_period = period_charge[period_charge['charging_source'] == 'solar_charging']
                grid_charge_in_period = period_charge[period_charge['charging_source'] == 'grid_charging']
                
                solar_excess = solar_charge_in_period['pv_input_power_1'].sum() * time_per_row_hours / 1000 if len(solar_charge_in_period) > 0 else max(0, solar_gen - load)
                grid_to_battery = grid_charge_in_period['grid_power_input_active_total'].sum() * time_per_row_hours / 1000 if len(grid_charge_in_period) > 0 else max(0, grid_draw - grid_to_load)
                
                chart_data.append({
                    'Period': f"P{i+1}",
                    '☀️ Solar Load': solar_to_load,
                    '⚡ Grid Load': grid_to_load,
                    '🔋 Battery Load': battery_to_load,
                    '☀️ Solar Battery': solar_excess,
                    '⚡ Grid Battery': grid_to_battery,
                    'Total': load
                })
            
            df_chart = pd.DataFrame(chart_data)
            
            fig_dual = px.bar(
                df_chart, x='Period', 
                y=['☀️ Solar Load', '⚡ Grid Load', '🔋 Battery Load'],
                title="⚡Dual Supply: Load Distribution by Source (Units)",
                barmode='stack',
                color_discrete_map={
                    '☀️ Solar Load': '#FFD700',
                    '⚡ Grid Load': '#1E90FF',
                    '🔋 Battery Load': '#00CC96'
                }
            )
            fig_dual.update_layout(yaxis_title="Units", dragmode=False)
            st.plotly_chart(fig_dual, width="stretch", theme=None, config={
                'responsive': True,
                'displayModeBar': False,
                'scrollZoom': False,
                'doubleClick': 'reset',
                'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
            })
            
            fig_battery_charge = px.bar(
                df_chart, x='Period',
                y=['☀️ Solar Battery', '⚡ Grid Battery'],
                title="🔋 Battery Charging During Dual Supply (Units)",
                barmode='group',
                color_discrete_map={
                    '☀️ Solar Battery': '#FFD700',
                    '⚡ Grid Battery': '#1E90FF'
                }
            )
            fig_battery_charge.update_layout(yaxis_title="Units", dragmode=False)
            st.plotly_chart(fig_battery_charge, width="stretch", theme=None, config={
                'responsive': True,
                'displayModeBar': False,
                'scrollZoom': False,
                'doubleClick': 'reset',
                'modeBarButtonsToRemove': ['lasso2d', 'select2d', 'zoom2d', 'zoomIn2d', 'zoomOut2d', 'autoScale2d', 'resetScale2d']
            })
            
            with st.expander("🔋 Battery Charging Timeline"):
                all_charge_records = day_df_charge[day_df_charge['charging_source'].isin(['solar_charging', 'grid_charging', 'other_charging'])]
                if len(all_charge_records) > 0:
                    st.write(f"**Total Charging Records:** {len(all_charge_records)}")
                    st.write(f"**Solar Charging:** {len(solar_charge_records)} records")
                    st.write(f"**Grid Charging:** {len(grid_charge_records)} records")
                    
                    charge_timeline = all_charge_records[[datetime_col, battery_voltage_col, 'charging_source']].copy()
                    charge_timeline['Time'] = charge_timeline[datetime_col].dt.strftime('%H:%M')
                    st.dataframe(charge_timeline[['Time', battery_voltage_col, 'charging_source']], width="stretch")
                else:
                    st.info("No battery charging detected")


            # Dual Supply Periods Detail - AFTER Battery Charging chart
            for i, p in enumerate(dual_periods):
                with st.expander(f"⏰ Solar + Grid Period {i+1}: {format_time(p['start'])} - {format_time(p['end'])} ({format_duration(p['duration_hours'])})"):
                    
                    solar_gen = p['solar_kwh']
                    grid_draw = p['grid_kwh']
                    load = p['load_kwh']
                    
                    solar_to_load = min(solar_gen, load)
                    remaining_load = load - solar_to_load
                    grid_to_load = min(grid_draw, remaining_load)
                    remaining_grid = grid_draw - grid_to_load
                    battery_to_load = remaining_load - grid_to_load
                    
                    solar_excess = max(0, solar_gen - load)
                    grid_to_battery = remaining_grid
                    
                    col_a, col_b, col_c = st.columns(3)
                    col_a.metric("🏠 Total Load", f"{load:.2f} units")
                    col_b.metric("☀️ Solar Generate", f"{solar_gen:.2f} units")
                    col_c.metric("⚡ Grid Draw", f"{grid_draw:.2f} units")
                    
                    st.markdown("**Source-wise load consumption:**")
                    col_x, col_y, col_z = st.columns(3)
                    col_x.metric("☀️ Solar Se", f"{solar_to_load:.2f} units")
                    col_y.metric("⚡ Grid Se", f"{grid_to_load:.2f} units")
                    col_z.metric("🔋 Battery Se", f"{battery_to_load:.2f} units")
                    
                    st.markdown("**Battery Charging:**")
                    col_bat1, col_bat2 = st.columns(2)
                    col_bat1.metric("☀️ Solar Excess", f"{solar_excess:.2f} units")
                    col_bat2.metric("⚡ Grid", f"{grid_to_battery:.2f} units")
                    
                    st.markdown("**Average Power:**")
                    col_r, col_g, col_b = st.columns(3)
                    col_r.metric("☀️ Solar", f"{p['avg_solar']:.0f} W")
                    col_g.metric("⚡ Grid", f"{p['avg_grid']:.0f} W")
                    col_b.metric("🏠 Load", f"{p['avg_load']:.0f} W")
                    
                    verify = solar_to_load + grid_to_load + battery_to_load
                    st.caption(f"✓ Verify: {solar_to_load:.2f} + {grid_to_load:.2f} + {battery_to_load:.2f} = {verify:.2f}")
        else:
            st.info("No dual supply periods found")
    else:
        st.info("Solar and grid were not active together on this date.")
    
# ===== MODE TIMELINE - Show Start Time and End Times for each period =====
    with st.expander("🕐 Periods by Power Source", expanded=False):
    
        def get_mode(row):
            if row['grid_power_input_active_total'] > 0:
                return 'grid'
            elif row['pv_input_power_1'] > 0:
                return 'solar'
            elif row['ac_output_active_power_total'] > 0:
                return 'battery'
            else:
                return 'idle'
        
        mode_cols = ['grid_power_input_active_total', 'pv_input_power_1', 'ac_output_active_power_total']
        if all(c in day_df_timeline.columns and pd.api.types.is_numeric_dtype(day_df_timeline[c]) for c in mode_cols):
            mode_conditions = [day_df_timeline[c] > 0 for c in mode_cols]
        else:
            mode_conditions = None
        day_df_timeline['mode'] = classify_rows(
            day_df_timeline, mode_conditions, ['grid', 'solar', 'battery'], 'idle', get_mode)
        
        def find_continuous_periods(df, mode):
            mode_df = df[df['mode'] == mode].copy()
            if len(mode_df) == 0:
                return []
            
            periods = []
            mode_df = mode_df.sort_values(datetime_col).reset_index(drop=True)
            
            start_time = mode_df.iloc[0][datetime_col]
            prev_time = start_time
            
            for i in range(1, len(mode_df)):
                current_time = mode_df.iloc[i][datetime_col]
                time_diff_minutes = (current_time - prev_time).total_seconds() / 60
                
                if time_diff_minutes > (time_per_row_hours * 60 * 1.5):
                    end_time = mode_df.iloc[i-1][datetime_col]
                    duration_hours = (end_time - start_time).total_seconds() / 3600
                    periods.append({
                        'start': start_time,
                        'end': end_time,
                        'duration_hours': duration_hours
                    })
                    start_time = current_time
                
                prev_time = current_time
            
            end_time = mode_df.iloc[-1][datetime_col]
            duration_hours = (end_time - start_time).total_seconds() / 3600
            periods.append({
                'start': start_time,
                'end': end_time,
                'duration_hours': duration_hours
            })
            
            return periods
        
        solar_periods = find_continuous_periods(day_df_timeline, 'solar')
        grid_periods = find_continuous_periods(day_df_timeline, 'grid')
        battery_periods = find_continuous_periods(day_df_timeline, 'battery')
        
        col_solar, col_grid, col_battery = st.columns(3)

        def render_mode_periods(column, title, mode_name, periods, total_hours):
            with column:
                st.markdown(f"#### {title}")
                if not periods:
                    st.info(f"No {mode_name} period")
                    return

                for i, period in enumerate(periods):
                    st.write(f"**Period {i+1}:**")
                    st.write(f"\U000023f0 {format_time(period['start'])} - {format_time(period['end'])}")
                    st.write(f"\U000023f1\ufe0f Duration: {format_duration(period['duration_hours'])}")
                    st.divider()
                st.success(f"Total: {format_duration(total_hours)}")

        render_mode_periods(col_solar, "\u2600\ufe0f Solar", "solar", solar_periods, solar_time_hours)
        render_mode_periods(col_grid, "\u26a1 Grid", "grid", grid_periods, grid_time_hours)
        render_mode_periods(col_battery, "\U0001f50b Battery", "battery", battery_periods, battery_time_hours)

    # ===== OTHER SECTIONS (AT END - COLLAPSED BY DEFAULT) =====
    with st.expander("🔋 Battery Voltage Summary", expanded=False):
        full_battery = day_df[(day_df[voltage_col] >= 28.5)]
        col1, col2 = st.columns(2)
        col1.metric("Full Battery (≈100%)", f"{len(full_battery)} records - (V) ≥ 28.5V")
        
        low_battery = day_df[(day_df[voltage_col] < 24.0)]
        col2.metric("Low Battery (≈0-20%)", f"{len(low_battery)} records - (V) < 24V")

    # Performance Score
    with st.expander("📊 Daily Reading Summary", expanded=False):
        # Battery mode now includes only records where load is running from battery
        battery_mode_time = len(battery_records)
        
        performance_score = (
            (len(full_battery) / len(day_df)) * 40 + 
            (len(grid_records) / len(day_df)) * 30 + 
            (1 - (battery_mode_time / len(day_df))) * 30
        )

        st.caption("A rough summary of this day's readings, not a diagnosis of inverter health or efficiency.")
        st.progress(int(performance_score))
        st.write(f"**Reading-based indicator: {round(performance_score, 1)} / 100**")
        st.info(
            "How it is calculated: 40% from readings at or above 28.5 V, "
            "30% from time on grid, and 30% from time not on battery. "
            "A higher value only reflects these rules; it does not confirm the inverter is healthy."
        )

    # Raw Data
    with st.expander("View Readings for This Date", expanded=False):
        st.dataframe(day_df)

else:
    # Clear date options when no data is loaded
    st.session_state["date_options"] = []
    st.session_state["selected_date"] = None
    st.info("Choose a spreadsheet in Load Your Data above to see the daily analysis.")
