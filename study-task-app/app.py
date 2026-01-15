from flask import Flask, render_template, request, redirect, url_for, flash
from db import get_conn, init_db

app = Flask(__name__, template_folder="html", static_folder="styles")
app.secret_key = "dev-secret"  # 提出用はこれでOK（本番では環境変数推奨）

# ✅ Flask 3.x では before_first_request が削除されたため使わない
# （初期化は __main__ で init_db() を呼ぶ）


@app.get("/")
def index():
    return redirect(url_for("tasks_list"))


# ---------- Subjects ----------
@app.get("/subjects")
def subjects_list():
    with get_conn() as conn:
        subjects = conn.execute(
            "SELECT * FROM subjects ORDER BY created_at DESC"
        ).fetchall()
    return render_template("subjects_list.html", subjects=subjects)


@app.route("/subjects/new", methods=["GET", "POST"])
def subjects_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        teacher = request.form.get("teacher", "").strip()
        day = request.form.get("day_of_week", "").strip()
        if not name:
            flash("科目名は必須です")
            return redirect(url_for("subjects_new"))
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO subjects(name, teacher, day_of_week) VALUES(?,?,?)",
                (name, teacher, day),
            )
        return redirect(url_for("subjects_list"))
    return render_template("subject_form.html", subject=None)


@app.route("/subjects/<int:sid>/edit", methods=["GET", "POST"])
def subjects_edit(sid: int):
    with get_conn() as conn:
        subject = conn.execute("SELECT * FROM subjects WHERE id=?", (sid,)).fetchone()
        if subject is None:
            flash("科目が見つかりません")
            return redirect(url_for("subjects_list"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            teacher = request.form.get("teacher", "").strip()
            day = request.form.get("day_of_week", "").strip()
            if not name:
                flash("科目名は必須です")
                return redirect(url_for("subjects_edit", sid=sid))
            conn.execute(
                "UPDATE subjects SET name=?, teacher=?, day_of_week=? WHERE id=?",
                (name, teacher, day, sid),
            )
            return redirect(url_for("subjects_list"))

    return render_template("subject_form.html", subject=subject)


@app.post("/subjects/<int:sid>/delete")
def subjects_delete(sid: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM subjects WHERE id=?", (sid,))
    return redirect(url_for("subjects_list"))


# ---------- Tasks ----------
@app.get("/tasks")
def tasks_list():
    q = request.args.get("q", "").strip()
    subject_id = request.args.get("subject_id", "").strip()
    only_undone = request.args.get("undone", "").strip()  # "1" なら未完了のみ
    sort = request.args.get("sort", "due")  # due / priority / created

    where = []
    params = []

    if q:
        where.append("(t.title LIKE ? OR t.memo LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])

    if subject_id:
        where.append("t.subject_id = ?")
        params.append(subject_id)

    if only_undone == "1":
        where.append("t.done = 0")

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    if sort == "priority":
        order_sql = "ORDER BY t.priority ASC, t.due_date ASC, t.created_at DESC"
    elif sort == "created":
        order_sql = "ORDER BY t.created_at DESC"
    else:
        # due: NULLは後ろに回したいのでCOALESCEで大きい日付にする
        order_sql = "ORDER BY COALESCE(t.due_date, '9999-12-31') ASC, t.priority ASC, t.created_at DESC"

    sql = f"""
    SELECT t.*, s.name AS subject_name
    FROM tasks t
    JOIN subjects s ON s.id = t.subject_id
    {where_sql}
    {order_sql}
    """

    with get_conn() as conn:
        tasks = conn.execute(sql, params).fetchall()
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name ASC").fetchall()

    return render_template(
        "tasks_list.html",
        tasks=tasks,
        subjects=subjects,
        q=q,
        subject_id=subject_id,
        undone=only_undone,
        sort=sort,
    )


@app.route("/tasks/new", methods=["GET", "POST"])
def tasks_new():
    with get_conn() as conn:
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name ASC").fetchall()
        if not subjects:
            flash("先に科目を追加してください")
            return redirect(url_for("subjects_new"))

        if request.method == "POST":
            subject_id = request.form.get("subject_id")
            title = request.form.get("title", "").strip()
            due_date = request.form.get("due_date", "").strip() or None
            priority = int(request.form.get("priority", "2"))
            memo = request.form.get("memo", "").strip()

            if not title:
                flash("課題タイトルは必須です")
                return redirect(url_for("tasks_new"))

            conn.execute(
                "INSERT INTO tasks(subject_id, title, due_date, priority, memo) VALUES(?,?,?,?,?)",
                (subject_id, title, due_date, priority, memo),
            )
            return redirect(url_for("tasks_list"))

    return render_template("task_form.html", task=None, subjects=subjects)


@app.route("/tasks/<int:tid>/edit", methods=["GET", "POST"])
def tasks_edit(tid: int):
    with get_conn() as conn:
        task = conn.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
        if task is None:
            flash("課題が見つかりません")
            return redirect(url_for("tasks_list"))
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name ASC").fetchall()

        if request.method == "POST":
            subject_id = request.form.get("subject_id")
            title = request.form.get("title", "").strip()
            due_date = request.form.get("due_date", "").strip() or None
            priority = int(request.form.get("priority", "2"))
            memo = request.form.get("memo", "").strip()
            done = 1 if request.form.get("done") == "1" else 0

            if not title:
                flash("課題タイトルは必須です")
                return redirect(url_for("tasks_edit", tid=tid))

            conn.execute(
                "UPDATE tasks SET subject_id=?, title=?, due_date=?, priority=?, memo=?, done=? WHERE id=?",
                (subject_id, title, due_date, priority, memo, done, tid),
            )
            return redirect(url_for("tasks_list"))

    return render_template("task_form.html", task=task, subjects=subjects)


@app.post("/tasks/<int:tid>/toggle")
def tasks_toggle(tid: int):
    with get_conn() as conn:
        row = conn.execute("SELECT done FROM tasks WHERE id=?", (tid,)).fetchone()
        if row is None:
            flash("課題が見つかりません")
            return redirect(url_for("tasks_list"))
        new_done = 0 if row["done"] == 1 else 1
        conn.execute("UPDATE tasks SET done=? WHERE id=?", (new_done, tid))
    return redirect(url_for("tasks_list"))


@app.post("/tasks/<int:tid>/delete")
def tasks_delete(tid: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM tasks WHERE id=?", (tid,))
    return redirect(url_for("tasks_list"))


if __name__ == "__main__":
    init_db()          # ✅ 起動時にDB初期化（Flask 3.x対応）
    app.run(debug=True)
