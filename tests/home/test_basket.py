import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from home.forms.basket import SAMPLE_EXISTING_PROJECTS, ProjectAssignmentForm
from home.models import Basket, BasketItem


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(email="basket@example.com", password="x")


@pytest.fixture
def logged_in_client(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def basket(user):
    basket = Basket.objects.create(user=user)
    for n in range(3):
        BasketItem.objects.create(basket=basket, dataset_urn=f"urn:{n}", dataset_name=f"Dataset {n}")
    return basket


def _ids(basket, *indexes):
    items = list(basket.items.order_by("dataset_urn"))
    return [items[i].id for i in indexes]


@pytest.mark.django_db
class TestProjectAssignmentForm:
    def test_new_project_requires_name(self):
        form = ProjectAssignmentForm({"project_choice": "new", "new_project_name": "  "}, existing_projects=[])
        assert not form.is_valid()
        assert "new_project_name" in form.errors

    def test_existing_project_must_be_in_list(self):
        form = ProjectAssignmentForm(
            {"project_choice": "existing", "existing_project": "Nope"}, existing_projects=["Real"]
        )
        assert not form.is_valid()
        assert "existing_project" in form.errors

    def test_valid_choices_expose_project_name(self):
        new = ProjectAssignmentForm({"project_choice": "new", "new_project_name": " Mine "}, existing_projects=[])
        assert new.is_valid() and new.cleaned_data["project_name"] == "Mine"
        existing = ProjectAssignmentForm(
            {"project_choice": "existing", "existing_project": "Real"}, existing_projects=["Real"]
        )
        assert existing.is_valid() and existing.cleaned_data["project_name"] == "Real"


@pytest.mark.django_db
class TestBasketProjectViews:
    def test_basket_page_renders_checkboxes_and_default_project_text(self, logged_in_client, basket):
        response = logged_in_client.get(reverse("home:basket_view"))
        content = response.content.decode()
        assert response.status_code == 200
        assert content.count('name="selected"') == 3
        assert content.count("No project selected") == 3
        assert "Add to project" not in content

    def test_existing_project_dropdown_lists_three_projects(self, logged_in_client, basket):
        content = logged_in_client.get(reverse("home:basket_view")).content.decode()
        assert len(SAMPLE_EXISTING_PROJECTS) == 3
        for name in SAMPLE_EXISTING_PROJECTS:
            assert f'value="{name}"' in content

    def test_assigned_project_name_is_shown(self, logged_in_client, basket):
        basket.items.update(project_name="Spike")
        content = logged_in_client.get(reverse("home:basket_view")).content.decode()
        assert "No project selected" not in content
        assert "Spike" in content

    def test_assign_new_project_to_ticked_items_only(self, logged_in_client, basket):
        first, second = _ids(basket, 0, 1)
        response = logged_in_client.post(
            reverse("home:basket_assign_project"),
            {"selected": [first, second], "project_choice": "new", "new_project_name": "Spike"},
        )
        assert response.status_code == 302
        assert basket.items.get(id=first).project_name == "Spike"
        assert basket.items.get(id=second).project_name == "Spike"
        assert basket.items.exclude(id__in=[first, second]).get().project_name == ""

    def test_assign_without_selection_shows_error(self, logged_in_client, basket):
        response = logged_in_client.post(
            reverse("home:basket_assign_project"), {"project_choice": "new", "new_project_name": "Spike"}
        )
        assert response.status_code == 200
        assert "Select at least one dataset" in response.content.decode()
        assert not basket.items.exclude(project_name="").exists()

    def test_assign_without_project_choice_shows_error(self, logged_in_client, basket):
        (item_id,) = _ids(basket, 0)
        response = logged_in_client.post(reverse("home:basket_assign_project"), {"selected": [item_id]})
        assert "Select whether to use an existing project" in response.content.decode()

    def test_cannot_assign_other_users_items(self, logged_in_client, basket, db):
        other = Basket.objects.create(user=get_user_model().objects.create_user(email="o@example.com", password="x"))
        foreign = BasketItem.objects.create(basket=other, dataset_urn="urn:f", dataset_name="Foreign")
        logged_in_client.post(
            reverse("home:basket_assign_project"),
            {"selected": [foreign.id], "project_choice": "new", "new_project_name": "Spike"},
        )
        foreign.refresh_from_db()
        assert foreign.project_name == ""

    def test_process_requires_selection(self, logged_in_client, basket):
        response = logged_in_client.post(reverse("home:basket_process"), {})
        assert "Select at least one dataset" in response.content.decode()

    def test_process_requires_project_on_each_ticked_item(self, logged_in_client, basket):
        (item_id,) = _ids(basket, 0)
        response = logged_in_client.post(reverse("home:basket_process"), {"selected": [item_id]})
        assert "before processing" in response.content.decode()

    def test_process_succeeds_for_ticked_items_with_project(self, logged_in_client, basket):
        first, second = _ids(basket, 0, 1)
        basket.items.filter(id=first).update(project_name="Spike")
        response = logged_in_client.post(reverse("home:basket_process"), {"selected": [first]}, follow=True)
        assert "1 dataset submitted for processing in: Spike" in response.content.decode()
        # Unticked item without a project doesn't block processing
        assert basket.items.get(id=second).project_name == ""

    def test_remove_htmx_returns_updated_content_and_widget(self, logged_in_client, basket):
        (item_id,) = _ids(basket, 0)
        response = logged_in_client.post(
            reverse("home:basket_remove_item", args=[item_id]), headers={"HX-Request": "true"}
        )
        content = response.content.decode()
        assert basket.items.count() == 2
        assert "You have selected <strong>2</strong>" in content
        assert 'hx-swap-oob="true"' in content

    def test_remove_without_htmx_redirects(self, logged_in_client, basket):
        (item_id,) = _ids(basket, 0)
        response = logged_in_client.post(reverse("home:basket_remove_item", args=[item_id]))
        assert response.status_code == 302
        assert basket.items.count() == 2

    def test_anonymous_cannot_use_endpoints(self, client):
        # Dev auto-login is disabled under pytest, so the user really is anonymous
        for name in ("home:basket_assign_project", "home:basket_process"):
            assert client.post(reverse(name)).status_code == 400


@pytest.mark.django_db
class TestBasketAdd:
    data = {"dataset_urn": "urn:new", "dataset_name": "New dataset", "dataset_type": "table"}

    def test_add_new_item(self, logged_in_client, user):
        response = logged_in_client.post(reverse("home:basket_add_item"), self.data)
        content = response.content.decode()
        assert response.status_code == 200
        assert 'Added "New dataset" to your selection' in content
        assert "govuk-notification-banner--success" in content
        assert "1 dataset selected" in content
        assert Basket.objects.get(user=user).items.count() == 1

    def test_adding_duplicate_says_already_selected(self, logged_in_client, user):
        logged_in_client.post(reverse("home:basket_add_item"), self.data)
        response = logged_in_client.post(reverse("home:basket_add_item"), self.data)
        content = response.content.decode()
        assert "is already in your selection" in content
        assert "govuk-notification-banner--success" not in content
        assert Basket.objects.get(user=user).items.count() == 1

    def test_missing_fields_rejected(self, logged_in_client):
        assert logged_in_client.post(reverse("home:basket_add_item"), {"dataset_urn": "x"}).status_code == 400
