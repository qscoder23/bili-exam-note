class BiliNoteError(Exception):
    pass


class BiliUrlParseError(BiliNoteError):
    pass


class BiliMetadataError(BiliNoteError):
    pass


class SubtitleNotFoundError(BiliNoteError):
    pass


class AsrFailedError(BiliNoteError):
    pass


class LLMRequestError(BiliNoteError):
    pass


class LLMJsonParseError(BiliNoteError):
    pass


class ObsidianWriteError(BiliNoteError):
    pass
