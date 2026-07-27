# EXAMPLE — the same work without N+1. loophound passes this.

def order_totals(order_ids):
    # One query for all orders, then iterate in memory.
    orders = Order.objects.filter(id__in=order_ids)
    return [o.total for o in orders]


def author_book_counts(authors):
    # annotate counts in the database — one query, no per-author lookups.
    rows = authors.annotate(n=Count("books"))
    return {a.id: a.n for a in rows}


def sqlalchemy_lookup(session, user_ids):
    # One query with an IN clause instead of one per id.
    return session.query(User).filter(User.id.in_(user_ids)).all()
