"""Standard page-number pagination matching the MailGenius AI API contract."""

from rest_framework.pagination import PageNumberPagination

from core.responses import success_response


class StandardResultsSetPagination(PageNumberPagination):
    """Default 20 items per page, configurable up to 100 via ?page_size=."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return success_response(
            message="Records retrieved successfully",
            data={
                "items": data,
                "pagination": {
                    "page": self.page.number,
                    "page_size": self.get_page_size(self.request),
                    "total_items": self.page.paginator.count,
                    "total_pages": self.page.paginator.num_pages,
                    "has_next": self.page.has_next(),
                    "has_previous": self.page.has_previous(),
                },
            },
        )
