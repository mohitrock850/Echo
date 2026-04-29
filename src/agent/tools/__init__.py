# src/agent/tools/__init__.py
from .time_system      import get_current_time, get_system_info
from .web_search       import web_search
from .weather          import get_weather
from .reminders        import add_reminder, list_reminders, delete_reminder, clear_reminders
from .memory_tool      import remember_fact
from .filesystem       import (
    read_file, write_file, delete_file,
    list_directory, file_info, create_directory,
    delete_directory, search_files,
)
from .github           import (
    clone_repo, open_in_vscode, git_status, git_commit, git_push, git_pull,
    create_branch, list_branches, git_log, github_search_repos, list_my_repos,
    list_repo_structure, github_repo_info,
)
from .system_control   import (
    open_application, set_volume, mute_volume, take_screenshot,
    get_battery_status, list_running_processes, kill_process,
    lock_computer, get_system_stats,
)
from .clipboard        import read_clipboard, write_clipboard, clear_clipboard
from .code_runner      import run_python_code, run_python_file, run_shell_command
from .scheduler_tools  import schedule_reminder, list_scheduled_reminders, cancel_scheduled_reminder

all_tools = [
    get_current_time, get_system_info,
    web_search, get_weather,
    add_reminder, list_reminders, delete_reminder, clear_reminders,
    read_file, write_file, delete_file, list_directory,
    file_info, create_directory, delete_directory, search_files,
    remember_fact,
    clone_repo, open_in_vscode, git_status, git_commit, git_push, git_pull,
    create_branch, list_branches, git_log, github_search_repos, list_my_repos,
    list_repo_structure, github_repo_info,
    open_application, set_volume, mute_volume, take_screenshot,
    get_battery_status, list_running_processes, kill_process,
    lock_computer, get_system_stats,
    read_clipboard, write_clipboard, clear_clipboard,
    run_python_code, run_python_file, run_shell_command,
    schedule_reminder, list_scheduled_reminders, cancel_scheduled_reminder,
]