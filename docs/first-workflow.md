# First Workflow Tutorial

1. Start OpenFlow and open `http://127.0.0.1:5173`.
2. Navigate to **Studio** (or click **New Workflow** on the Overview page).
3. A **Manual Trigger** node is placed on the canvas automatically.
4. From the left Node Palette, drag or click **Text Formatter** (`data.text_format`) and **Write File** (`file.write`).
5. Connect `Manual Trigger -> Text Formatter -> Write File`.
6. Click **Text Formatter** and set:
   - **Text / Template:** `Hello {{ default($input.name, 'OpenFlow') }}!`
   - **Operation:** `upper`
7. Click **Write File** and set:
   - **File Path:** `hello.txt`
   - **Content:** `{{ $input.text }}`
8. Click **Save**, then click **Run**.
9. Click any node and open the **Input / Output** tab in the inspector to view captured data and logs, or open **Executions** for full history.
10. Find your newly created file inside `data/sandbox/hello.txt`.
