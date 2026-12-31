from collections.abc import Callable

from oi_cli2.cli.adaptor.AtCoderAdaptor import AtCoder, atcoder_gen
from oi_cli2.cli.adaptor.Codeforces.Codeforces import Codeforces
from oi_cli2.cli.adaptor.Codeforces.CodeforcesAdaptor import codeforces_gen
from oi_cli2.model.Account import Account
from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.utils.Provider2 import Provider2

reg_list: dict[str, Callable[[Account, Provider2], BaseOj]] = {
    Codeforces.__name__: codeforces_gen,
    AtCoder.__name__: atcoder_gen,
}
