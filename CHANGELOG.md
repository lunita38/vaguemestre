# Journal des versions

## 0.1.4

- Carte : les livraisons du jour tiennent sur une seule ligne, avec l'heure si le transporteur la donne. « Prochaine livraison » n'apparaît que s'il n'y en a pas aujourd'hui, et sans « 00:00 » quand l'heure est inconnue.
- Un colis redirigé vers un point relais après des échecs de livraison est rangé dans « À retirer » et compté, même si le transporteur (Colis Privé) laisse le statut « problème ». Une fois remis, il passe dans « Livrés ».
- Carte : les tuiles du haut reprennent les chiffres des catégories dépliables. « Livrés » suit la période choisie.

## 0.1.3

- Carte : le code de retrait est affiché sur le colis quand l'intégration du transporteur le fournit (Vinted Go et InPost aujourd'hui). Il disparaît une fois le colis retiré.

## 0.1.2

- Carte : la fraîcheur des sources montre aussi les transporteurs dont les capteurs portent un nom anglais (UPS) ou un autre ordre de mots (DHL).
- Carte : une source qui n'a encore aucun colis à relever est « En attente », et non plus en échec.

## 0.1.1

- Plusieurs adresses Gmail : sur la page de l'intégration, « Ajouter une adresse Gmail ». Elles partagent les réglages, la liste, le compteur, les fusions et les commandes.
- Un colis annoncé à deux adresses n'est ajouté qu'une fois.
- Une adresse en panne n'empêche pas de lire les autres. L'état de chacune est dans le capteur « Dernière lecture ».
- La première lecture d'une adresse ajoutée n'agit jamais, même hors mode observation.

## 0.1.0

Première version.

- Lecture des mails de 17 transporteurs dans Gmail : le colis est ajouté à son intégration de suivi, ou rangé dans une liste de tâches si cette intégration n'est pas installée.
- Mode observation, actif au départ : tout est lu et noté dans le journal, rien n'est ajouté ni déplacé.
- Après lecture, au choix : ne rien faire, marquer comme lu, étiqueter, ou étiqueter et archiver.
- Compteur des colis à retirer tenu à jour, notification au choix à chaque nouveau colis.
- Fusion des doublons et commandes en plusieurs colis, sans limite de nombre.
- Carte « Mes colis » livrée avec l'intégration, avec son éditeur.
