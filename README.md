<img src="images/logo.png" alt="Vaguemestre" width="160">

# Vaguemestre

Le vaguemestre est la personne chargée de distribuer le courrier. Celui-ci lit dans Gmail les mails des transporteurs et ajoute tes colis tout seul dans Home Assistant.

Il travaille avec [Parcel Aggregator](https://github.com/ha-parcel-integrations/ha-parcel-aggregator) et les intégrations de transporteurs de la même famille, qui font le suivi. Projet indépendant de cette famille.

## Dernière version : 0.1.4

Dans la carte, les livraisons du jour tiennent sur une seule ligne, avec l'heure si le transporteur la donne. Le détail est dans le [CHANGELOG](CHANGELOG.md).
- Un colis redirigé vers un point relais après des échecs de livraison est rangé dans « À retirer » et compté, même si le transporteur (Colis Privé) laisse le statut « problème ». Une fois remis, il passe dans « Livrés ».
- Carte : les tuiles du haut reprennent les chiffres des catégories dépliables. « Livrés » suit la période choisie.

## Installation

1. Dans **Paramètres › Marketplace**, ajoute ce dépôt (**Ajouter depuis un lien**) comme intégration, puis installe **Vaguemestre**.
2. Redémarre Home Assistant.
3. Dans Gmail sur ordinateur, vérifie **Paramètres › Libellés › Tous les messages › Afficher dans IMAP**.
4. Crée un [mot de passe d'application Google](https://myaccount.google.com/apppasswords) (la validation en deux étapes doit être active).
5. **Paramètres › Appareils et services › Ajouter une intégration › Vaguemestre**, puis saisis l'adresse et ce mot de passe.

6. Pour une autre adresse : sur la page de Vaguemestre, **Ajouter une adresse Gmail**. Refais les étapes 3 et 4 avec ce compte Google.

L'intégration démarre en **mode observation** : elle lit les mails et note dans son journal ce qu'elle ferait, sans rien ajouter ni déplacer. Quand le journal te convient, décoche « Mode observation » dans **Configurer**.

## Transporteurs

Tous sont surveillés d'office ; tu peux en ignorer dans **Configurer**. Si l'intégration du transporteur est installée, le colis y est suivi. Sinon, il est rangé dans la liste des colis sans suivi. Installer l'intégration plus tard suffit pour que ses prochains colis soient suivis.

| Transporteur | Lecture des mails |
| --- | --- |
| La Poste, Colissimo, Chronopost, Mondial Relay, GOFO, DPD, Colis Privé | motifs établis d'après de vrais mails |
| GLS, DHL | motifs supposés |
| UPS, FedEx, Colisweb, Paack, Nova Post, YunExpress, Cainiao, 4PX, SunYou, Equick | motifs supposés, tirés des formats de numéros acceptés par leurs intégrations |

« Supposé » veut dire que ni l'adresse d'expédition ni la forme du mail n'ont été vérifiées. Un mail d'un transporteur connu dont le numéro n'est pas trouvé est compté dans le capteur « Mails non reconnus ».

Amazon et Vinted Go se suivent par un compte, sans numéro à relever. Amazon Shipping n'est pas reconnu. Les transporteurs de la famille qui ne livrent pas en France ne sont pas traités.

## La carte

« Mes colis » est servie par l'intégration : rien à ajouter dans les ressources. Elle est dans **Ajouter une carte**, avec un éditeur. Après une mise à jour, si l'application garde l'ancienne carte, un bouton **Recharger** apparaît.

```yaml
type: custom:vaguemestre-card
```

## Entités

| Entité | Contenu |
| --- | --- |
| Regroupements | fusions et commandes, lues par la carte |
| Dernière lecture | heure du dernier relevé de Gmail, et état de chaque adresse |
| Mails non reconnus | mails de transporteurs sans numéro trouvé |
| Journal | ce qui a été fait, ou ce qui l'aurait été en mode observation |
| Relever le courrier | bouton pour lire Gmail tout de suite |

## Actions

| Action | Effet |
| --- | --- |
| `vaguemestre.suivre` | suit un colis, ou le range dans la liste |
| `vaguemestre.fusionner`, `separer` | plusieurs numéros pour un même colis |
| `vaguemestre.regrouper`, `detacher` | commande en plusieurs colis |
| `vaguemestre.fusionner_ligne` | donne le nom d'une ligne de la liste à un colis suivi |
| `vaguemestre.relire` | relit les mails des derniers jours |
| `vaguemestre.importer` | reprend d'anciennes entrées `input_text.colis_*` |

## Vie privée

Le mot de passe d'application reste dans Home Assistant. Seuls les mails envoyés par les transporteurs surveillés sont ouverts, et leur contenu n'est transmis à personne : seul le numéro est donné à l'intégration du transporteur.

## Développement

```
pip install homeassistant pytest pytest-homeassistant-custom-component aioimaplib
pytest
```

Pour ajouter un transporteur : une ligne dans `custom_components/vaguemestre/transporteurs/autres.py` et un cas dans `tests/test_lecture.py`.
