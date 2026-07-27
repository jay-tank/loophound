# EXAMPLE — N+1 queries. loophound flags both patterns.

def order_totals(order_ids):
    totals = []
    for oid in order_ids:
        # NP001: one query per id — N extra round-trips.
        order = Order.objects.get(id=oid)
        totals.append(order.total)
    return totals


def author_book_counts(authors):
    counts = {}
    for author in authors:
        # NP002: related collection fetched per iteration.
        counts[author.id] = author.books.all().count()
    return counts


def sqlalchemy_lookup(session, user_ids):
    # NP001 inside a comprehension.
    return [session.query(User).get(uid) for uid in user_ids]
