from django import forms

PROJECT_MAX_LENGTH = 250

# Spike only: hardcoded stand-ins for a real list of the user's projects.
SAMPLE_EXISTING_PROJECTS = ["Reoffending analysis", "Prison population forecast", "Court backlog review"]

CHOICE_EXISTING = "existing"
CHOICE_NEW = "new"


def get_existing_projects() -> list[str]:
    return list(SAMPLE_EXISTING_PROJECTS)


class ProjectAssignmentForm(forms.Form):
    project_choice = forms.ChoiceField(
        choices=[(CHOICE_EXISTING, "Add to an existing project"), (CHOICE_NEW, "Create a new project")],
        widget=forms.RadioSelect,
        error_messages={"required": "Select whether to use an existing project or create a new one"},
    )
    existing_project = forms.CharField(required=False)
    new_project_name = forms.CharField(required=False, max_length=PROJECT_MAX_LENGTH)

    def __init__(self, *args, existing_projects=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.existing_projects = list(existing_projects)

    def clean(self):
        cleaned = super().clean()
        choice = cleaned.get("project_choice")
        if choice == CHOICE_EXISTING:
            name = cleaned.get("existing_project", "").strip()
            if name not in self.existing_projects:
                self.add_error("existing_project", "Select a project")
            cleaned["project_name"] = name
        elif choice == CHOICE_NEW and "new_project_name" not in self.errors:
            name = cleaned.get("new_project_name", "").strip()
            if not name:
                self.add_error("new_project_name", "Enter a project name")
            cleaned["project_name"] = name
        return cleaned
