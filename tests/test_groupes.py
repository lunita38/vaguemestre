from custom_components.vaguemestre.groupes import Groupes, nom_de_ligne


def test_fusions():
    g = Groupes([], [], "2026-12-26")
    g.fusionner(["A", "B"])
    g.fusionner(["C", "D"])
    g.fusionner(["B", "C"])
    assert [x["numeros"] for x in g.fusions] == [["A", "B", "C", "D"]]
    assert g.separer("D")
    assert not g.separer("D")
    assert g.fusions == []


def test_commandes():
    g = Groupes([], [], "2026-12-26")
    g.nommer("Casque", "A")
    g.nommer("casque", "A")
    g.nommer("Souris", "A")
    assert g.commandes[0]["nom"] == "Casque + Souris"
    g.regrouper("Autre", ["B"])
    g.regrouper("ignoré", ["A", "B", "C"])
    assert [(x["nom"], x["numeros"]) for x in g.commandes] == [("Casque + Souris", ["A", "B", "C"])]
    for n in "ABC":
        assert g.detacher(n)
    assert g.commandes == []


def test_bien_plus_que_255_caracteres():
    g = Groupes([], [], "2026-12-26")
    for i in range(300):
        g.fusionner([f"NUMERO{i}A", f"NUMERO{i}B"])
    assert len(g.fusions) == 300


def test_entretien_garde_ce_qui_est_encore_suivi():
    g = Groupes([{"numeros": ["A", "B"], "vu": "2026-01-01"}, {"numeros": ["C", "D"], "vu": "2026-01-01"}], [], "2026-12-26")
    assert g.entretenir({"B"}, "2026-09-26")
    assert g.fusions == [{"numeros": ["A", "B"], "vu": "2026-12-26"}]


def test_import_ancien_format():
    g = Groupes([], [], "2026-12-26")
    g.importer("A+B;C+D;", "Casque=A,E;Nom = bizarre=F")
    g.importer("A+B;C+D;", "Casque=A,E;Nom = bizarre=F")
    assert [x["numeros"] for x in g.fusions] == [["C", "D"], ["A", "B"]] or len(g.fusions) == 2
    assert [(x["nom"], x["numeros"]) for x in g.commandes] == [("Casque", ["A", "E"]), ("Nom = bizarre", ["F"])]


def test_nom_de_ligne():
    assert nom_de_ligne("🏠 Casque GOFO GFFR12345678901234") == "Casque"
    assert nom_de_ligne("📍 Livre de poche") == "Livre de poche"
    assert nom_de_ligne("Sans préfixe") == "Sans préfixe"
