import strawberry
from graphql_api.queries.doctor import DoctorQuery
from graphql_api.queries.lab_catalog import LabCatalogQuery
from graphql_api.queries.appointment import AppointmentQuery
from graphql_api.queries.lab_booking import LabBookingQuery
from graphql_api.queries.banner import BannerQuery
from graphql_api.queries.settings import SettingsQuery
from graphql_api.queries.story import StoryQuery
from graphql_api.mutations.base import Mutation

@strawberry.type
class Query(DoctorQuery, LabCatalogQuery, AppointmentQuery, LabBookingQuery, BannerQuery, SettingsQuery, StoryQuery):
    pass

schema = strawberry.Schema(query=Query, mutation=Mutation)