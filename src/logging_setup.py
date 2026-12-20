import logging
import os
import warnings


def setup_logging(verbose: bool = False) -> None:
    """Affiche les messages du projet et fait taire les bibliothèques.

    Sans cela, huggingface_hub et httpx impriment une ligne par requête HTTP
    à chaque chargement du modèle.
    """
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    warnings.filterwarnings("ignore", module="huggingface_hub")

    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )
    logging.getLogger("src").setLevel(logging.INFO)
    try:
        from huggingface_hub.utils import logging as hf_logging

        hf_logging.set_verbosity_error()
    except ImportError:
        pass
