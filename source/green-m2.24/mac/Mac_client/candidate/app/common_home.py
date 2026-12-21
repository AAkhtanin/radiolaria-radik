"""One review-bound application mode per isolated Home. No command selects a mode."""
from config import pilot_genesis
from . import public_documents as p


def profile(build):
    pins,review=pilot_genesis.build_facts(build)
    key=review.get('r10_profile')
    p.require(key in ('ordinary','estimate','bag','questions','planning','research',
                      'sampling','language','preference','live-estimate'),'separate_home_profile')
    return key


def attach(home,build,domain,facts):
    p.require(domain is home.domains and domain.build is build and domain.home is home
              and profile(build)=='questions' and not hasattr(home,'clarification'),
              'clarification_isolated')
    review=pilot_genesis.build_facts(build)[1]
    if 'local_rounds' in review:
        from .local_rounds import Desk
    else:
        from .bounded_questions import Desk
    home.clarification=Desk(domain,facts)
    return home.clarification
