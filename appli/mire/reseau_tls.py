"""
Contexte TLS commun aux appels réseau de Mire (vérification des mises à jour, annuaire des radios).

Pourquoi : dans l'appli compilée pour Mac, Python ne trouve pas les autorités de certification du système,
et une requête https échouerait sans rien dire (constaté sur PodAdmin). Le paquet certifi embarque les siennes.
"""

import ssl


def contexte_tls() -> ssl.SSLContext:
    """Contexte TLS qui s'appuie sur certifi s'il est installé, sur les autorités du système sinon."""
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())
