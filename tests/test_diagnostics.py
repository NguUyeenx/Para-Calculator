def test_diagnostics_redacts_secrets_in_messages_and_exception_text(tmp_path):
    import logging
    from core.diagnostics import configure_logging, register_secret
    root = tmp_path/'logs'
    configure_logging(root)
    register_secret('SENSITIVE-TOKEN-TEST')
    logger = logging.getLogger('para-test')
    try:
        raise ValueError('SENSITIVE-TOKEN-TEST')
    except ValueError:
        logger.exception('authorization=SENSITIVE-TOKEN-TEST')
    for handler in logging.getLogger().handlers:
        handler.flush()
    data = (root/'para.log').read_text(encoding='utf-8')
    assert 'SENSITIVE-TOKEN-TEST' not in data and '[redacted]' in data
