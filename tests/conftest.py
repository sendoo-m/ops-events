import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Project


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Load roles, lookup data and the demo data set once for the whole run."""
    with django_db_blocker.unblock():
        call_command("seed_demo", "--force", "--days", "10", verbosity=0)


@pytest.fixture
def users(db):
    User = get_user_model()
    return {u.username: u for u in User.objects.all()}


@pytest.fixture
def client_for(client):
    def _login(user):
        client.force_login(user)
        return client

    return _login


@pytest.fixture
def wonder(db):
    return Project.objects.get(name_en="Wonder Garden")


@pytest.fixture
def boulevard(db):
    return Project.objects.get(name_en="Boulevard City")
