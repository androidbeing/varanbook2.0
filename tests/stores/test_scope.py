import uuid

import pytest

from app.stores import OutsideScope, Scope


def test_missing_centre_is_not_all_centres():
    with pytest.raises(OutsideScope):
        Scope.centre(None)


def test_scope_names_one_centre_or_all():
    mine, other = uuid.uuid4(), uuid.uuid4()
    one = Scope.centre(mine)

    assert one.allows(mine)
    assert not one.allows(other)
    # Accounts of the platform admin have no centre.
    assert not one.allows(None)
    assert Scope.all_centres().allows(other)
    with pytest.raises(OutsideScope):
        one.require(other)
    with pytest.raises(OutsideScope):
        one.require_all_centres()
