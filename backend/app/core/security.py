from typing import List, Set

def user_has_access(user_roles: List[str], resource_acls: List[str]) -> bool:
    """
    Evaluates whether a user with given roles has access to a resource protected by resource_acls.
    Access is granted if:
    - resource_acls is empty or contains 'public'
    - user has 'admin' role
    - intersection between user_roles and resource_acls is non-empty
    """
    if not resource_acls or "public" in resource_acls:
        return True

    user_role_set: Set[str] = set(user_roles)
    if "admin" in user_role_set:
        return True

    return bool(user_role_set.intersection(set(resource_acls)))
