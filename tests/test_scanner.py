from scanner import scan_source


def codes(src):
    return [f.code for f in scan_source("t.py", src)]


def test_django_get_in_for_loop_is_np001():
    src = (
        "def f(ids):\n"
        "    for i in ids:\n"
        "        User.objects.get(id=i)\n"
    )
    assert "NP001" in codes(src)


def test_query_in_comprehension_is_np001():
    src = "def f(session, ids):\n    return [session.query(User).get(i) for i in ids]\n"
    assert "NP001" in codes(src)


def test_reverse_relation_on_loop_var_is_np002():
    src = (
        "def f(authors):\n"
        "    for a in authors:\n"
        "        a.books.all()\n"
    )
    cs = codes(src)
    assert "NP002" in cs and "NP001" not in cs


def test_flask_sqlalchemy_model_query_in_loop():
    src = (
        "def f(ids):\n"
        "    for i in ids:\n"
        "        User.query.get(i)\n"
    )
    assert "NP001" in codes(src)


def test_query_outside_loop_is_clean():
    src = "def f(ids):\n    return User.objects.filter(id__in=ids)\n"
    assert codes(src) == []


def test_annotate_then_attr_access_is_clean():
    src = (
        "def f(authors):\n"
        "    rows = authors.annotate(n=Count('books'))\n"
        "    return {a.id: a.n for a in rows}\n"
    )
    assert codes(src) == []


def test_dict_get_on_loop_var_not_flagged():
    # `.get()` on a loop variable is not a relation access -> no NP002 false positive.
    src = (
        "def f(rows):\n"
        "    for r in rows:\n"
        "        r.get('x')\n"
    )
    assert codes(src) == []


def test_str_count_on_loop_var_not_flagged():
    src = (
        "def f(items):\n"
        "    for s in items:\n"
        "        s.value.count('x')\n"
    )
    assert codes(src) == []


def test_plain_loop_without_orm_is_clean():
    src = (
        "def f(xs):\n"
        "    total = 0\n"
        "    for x in xs:\n"
        "        total += x\n"
        "    return total\n"
    )
    assert codes(src) == []


def test_inline_suppression_comment():
    src = (
        "def f(ids):\n"
        "    for i in ids:\n"
        "        User.objects.get(id=i)  # loophound:ignore\n"
    )
    assert codes(src) == []


def test_nested_sqlalchemy_session_execute():
    src = (
        "def f(db, ids):\n"
        "    for i in ids:\n"
        "        db.session.execute(select_user(i))\n"
    )
    assert "NP001" in codes(src)


def test_line_number_points_at_call():
    src = "def f(ids):\n    for i in ids:\n        User.objects.get(id=i)\n"
    fs = scan_source("t.py", src)
    assert fs and fs[0].line == 3


def test_syntax_error_returns_empty():
    assert scan_source("t.py", "def (:\n") == []
