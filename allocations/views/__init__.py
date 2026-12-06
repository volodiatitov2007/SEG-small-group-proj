"""The views of the application.

The views are grouped into modules. They are all imported here, so that
other code can keep using them as views.home, views.user_list, and so on.
"""

from .session_views import dashboard, home, log_in, log_out
from .user_management_views import (
    password,
    profile,
    superuser_required,
    user_create,
    user_delete,
    user_detail,
    user_list,
    user_update,
)
from .policy_views import policy_create, policy_delete, policy_list, policy_update
from .results_views import export_run_csv, project_detail, run_detail
from .run_views import start_run
from .project_views import project_create, project_delete, project_list, project_update
from .cohort_views import cohort_delete, cohort_detail, cohort_upload
