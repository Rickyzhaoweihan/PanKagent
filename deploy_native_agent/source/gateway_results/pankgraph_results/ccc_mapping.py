"""CCC schema compatibility; contexts arrive in the native graph JSON."""
CCC = 'CELL_CELL_COMMUNICATION'


def ccc_schema(result):
    """Apply the display aliases on older viewer snapshots."""
    panel = result.get('panel_presentation')
    if panel:
        panel.setdefault('relationship_labels', {})[CCC] = 'CCC'
        panel.setdefault('value_labels', {}).setdefault('data_source', {})['JP Cartailler / PanKbase CCC'] = 'PanKbase'
    for key, profile in result.get('profiles', {}).items():
        if key.startswith(f'edge:{CCC}__'):
            profile['title'] = 'CCC'
    return result


class CccMapping:
    def __init__(self, http, url, release, token_file):
        pass

    async def annotate(self, result):
        # Display must not issue an extra evidence query or ask a model to choose
        # a cell. Native projection supplies owned contexts and an explicit gate.
        return False
