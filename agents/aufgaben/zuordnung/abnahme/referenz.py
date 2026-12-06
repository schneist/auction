"""Reference: min-cost flow by successive shortest paths (Bellman-Ford on the residual graph)."""


def zuordne(kosten, kapazitaet):
    n, m = len(kosten), len(kapazitaet)
    q, s = n + m, n + m + 1
    graph = [[] for _ in range(n + m + 2)]

    def kante(u, v, cap, cost):
        graph[u].append([v, cap, cost, len(graph[v])])
        graph[v].append([u, 0, -cost, len(graph[u]) - 1])

    for i in range(n):
        kante(q, i, 1, 0)
        for j in range(m):
            if kosten[i][j] is not None:
                kante(i, n + j, 1, kosten[i][j])
    for j in range(m):
        kante(n + j, s, kapazitaet[j], 0)
    for _ in range(n):
        dist = [None] * len(graph)
        vor = [None] * len(graph)
        dist[q] = 0
        changed = True
        while changed:
            changed = False
            for u in range(len(graph)):
                if dist[u] is None:
                    continue
                for k, (v, cap, cost, _) in enumerate(graph[u]):
                    if cap > 0 and (dist[v] is None or dist[u] + cost < dist[v]):
                        dist[v], vor[v], changed = dist[u] + cost, (u, k), True
        if dist[s] is None:
            raise ValueError("keine vollständige Zuordnung")
        v = s
        while v != q:
            u, k = vor[v]
            graph[u][k][1] -= 1
            graph[v][graph[u][k][3]][1] += 1
            v = u
    ergebnis = []
    for i in range(n):
        ergebnis.append(next(v - n for v, cap, _, _ in graph[i] if n <= v < n + m and cap == 0))
    return ergebnis
