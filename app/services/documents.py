"""Document management rules: who may see and delete which documents.

Listing is already scoped by the repository query. Deletion re-checks
permission here in the service layer so the rule holds for every caller,
not only for the HTTP route.
"""

from app.domain.errors import AuthorizationError, NotFoundError


def list_documents_for_user(repository, user) -> list:
    return repository.list_documents(
        user.departments, user.role == "admin"
    )


def delete_document_for_user(repository, user, document_id: str):
    document = repository.get_document(document_id)
    if document is None:
        raise NotFoundError("Document not found")

    if not user.can_access(document.department):
        raise AuthorizationError(
            "You cannot delete documents of this department"
        )

    repository.delete_document(document_id)
    return document
