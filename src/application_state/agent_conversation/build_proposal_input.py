"""Decode the sole Build proposal input carrier shared by the writer proofs."""

from .source_writer_output import strict_json


def _check_semantic_offers(text):
    """Cross-check only the new offer carrier; host proof binds its work frame."""
    try:
        packet = strict_json(text)
    except ValueError:
        # Historical callers may pass arbitrary text. The proof parser rejects
        # malformed JSON before it can authorize a provider request.
        return text
    if not isinstance(packet, dict):
        return text
    work = packet.get('surface_work')
    work = work.get('build_work') if isinstance(work, dict) else None
    target = work.get('edit_target') if isinstance(work, dict) else None
    if not isinstance(target, dict) or target.get('kind') != 'offered_page_targets':
        return text
    offers, captured = target.get('offers'), target.get('captured')
    if (set(target) != {'kind', 'captured', 'offers'} or not isinstance(offers, list)
            or not offers or any(type(value) is not str or value not in {'page_body', 'page_end'} for value in offers)
            or offers != sorted(set(offers)) or not isinstance(captured, dict)
            or not (captured == {'kind': 'insert_at_caret'}
                    or set(captured) == {'kind', 'text'} and captured.get('kind') == 'replace_selection'
                    and isinstance(captured.get('text'), str))):
        raise ValueError('Malformed semantic Build page offers')
    if packet.get('task') == 'compose_current_page':
        for offer in ('page_body', 'page_end'):
            key = offer + '_offer'
            if (key in packet) != (offer in offers) or (key in packet and packet[key] is not True):
                raise ValueError('Build page offers differ from their work frame')
    elif any(key in packet for key in ('page_body_offer', 'page_end_offer')):
        raise ValueError('Only a page proposal can carry top-level Build offers')
    return text


def proposal_packet_text(body):
    value = body.get("input")
    if isinstance(value, str):
        return _check_semantic_offers(value)
    if not isinstance(value, list) or len(value) != 1:
        return None
    message = value[0]
    if (not isinstance(message, dict) or set(message) != {"role", "content"}
            or message["role"] != "user" or not isinstance(message["content"], list)
            or len(message["content"]) != 2):
        return None
    text, image = message["content"]
    if (not isinstance(text, dict) or set(text) != {"type", "text"}
            or text["type"] != "input_text" or not isinstance(text["text"], str)
            or not isinstance(image, dict) or set(image) != {"type", "image_url", "detail"}
            or image["type"] != "input_image" or image["detail"] != "high"
            or not isinstance(image["image_url"], str)
            or not image["image_url"].startswith("data:image/jpeg;base64,")):
        return None
    packet = strict_json(text["text"])
    if not isinstance(packet, dict) or packet.get("task") != "compose_current_page":
        return None
    return _check_semantic_offers(text["text"])
