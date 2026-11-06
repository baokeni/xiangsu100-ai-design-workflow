#!/usr/bin/env python3
"""Measure frozen-contract UI RGB MAE. Never modify or resize input imagery."""
import argparse
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageCms, ImageDraw, ImageStat, ImageChops


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rgb(path, untagged_srgb):
    with Image.open(path) as original:
        if original.format != 'PNG':
            raise ValueError('Comparison inputs must be frozen PNG screenshots/reference files')
        if 'A' in original.getbands() and original.getchannel('A').getextrema() != (255, 255):
            raise ValueError('Transparent comparison input; freeze an explicitly composited reference first')
        profile = original.info.get('icc_profile')
        if profile:
            description = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(profile))).strip()
            if 'srgb' not in description.lower().replace(' ', ''):
                raise ValueError('Non-sRGB profile: ' + description + '; no silent conversion')
        elif not untagged_srgb:
            raise ValueError('Untagged input requires a declared sRGB capture contract')
        return original.convert('RGB'), description if profile else 'untagged; sRGB declared by frozen contract'


def measure(contract_path, expected_sha, candidate_path):
    contract_path = Path(contract_path).resolve()
    candidate_path = Path(candidate_path).resolve()
    actual_sha = digest(contract_path)
    if actual_sha != expected_sha:
        raise ValueError('Frozen contract fingerprint mismatch')
    contract = json.loads(contract_path.read_text(encoding='utf-8'))
    if contract.get('colorSpace') != 'sRGB':
        raise ValueError('Only declared sRGB contracts are supported')
    canvas = contract['canvas']
    size = (canvas['width'], canvas['height'])
    if any(type(n) is not int or n <= 0 for n in size):
        raise ValueError('Canvas dimensions must be positive integers')
    ref = contract['reference']
    ref_path = (contract_path.parent / ref['path']).resolve()
    if digest(ref_path) != ref['sha256']:
        raise ValueError('Frozen reference fingerprint mismatch')
    reference, ref_profile = load_rgb(ref_path, contract.get('untaggedIsSRGB') is True)
    candidate, candidate_profile = load_rgb(candidate_path, contract.get('untaggedIsSRGB') is True)
    if reference.size != size or candidate.size != size:
        raise ValueError('Canvas mismatch; candidate resizing/registration is prohibited')
    if 'mask' in contract and 'exclusions' in contract:
        raise ValueError('Use either a frozen mask or frozen exclusion rectangles, not both')
    if 'mask' in contract:
        spec = contract['mask']
        mask_path = (contract_path.parent / spec['path']).resolve()
        if digest(mask_path) != spec['sha256']:
            raise ValueError('Frozen mask fingerprint mismatch')
        with Image.open(mask_path) as image:
            if image.mode != 'L' or image.size != size:
                raise ValueError('Mask must be L8 at the exact canvas size')
            mask = image.copy()
        histogram = mask.histogram()
        if sum(histogram[1:255]):
            raise ValueError('Mask must contain only0/255; no fuzzy text-edge weights')
    else:
        mask = Image.new('L', size, 255)
        draw = ImageDraw.Draw(mask)
        for exclusion in contract.get('exclusions', []):
            if not exclusion.get('id') or not exclusion.get('reason'):
                raise ValueError('Exclusions require id and reason')
            box = exclusion['boxXYXY']
            if len(box) != 4 or any(type(v) is not int for v in box):
                raise ValueError('Exclusion coordinates must be four integers')
            x0, y0, x1, y1 = box
            if not (0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]):
                raise ValueError('Exclusion outside the canvas')
            draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=0)
    valid = mask.histogram()[255]
    if valid == 0:
        raise ValueError('No valid UI pixels remain')
    difference = ImageChops.difference(reference, candidate)
    numerator = sum(ImageStat.Stat(difference, mask).sum)
    mae = numerator / (valid * 3)
    threshold = contract.get('threshold')
    if threshold is not None and (type(threshold) not in (int, float) or not 0 <= threshold <= 255):
        raise ValueError('Threshold must be a number from0 to255')
    return {'schemaVersion': 1, 'measuredAt': datetime.now(timezone.utc).isoformat(),
            'canvas': canvas, 'colorSpace': 'sRGB', 'referenceProfile': ref_profile, 'candidateProfile': candidate_profile,
            'contractSha256': actual_sha, 'referenceSha256': digest(ref_path), 'candidateSha256': digest(candidate_path),
            'validPixels': valid, 'excludedPixels': size[0] * size[1] - valid,
            'validCoveragePct': valid / (size[0] * size[1]) * 100,
            'numerator': numerator, 'denominator': valid * 3,
            'uiMAE': mae, 'threshold': threshold, 'meetsUIThreshold': mae <= threshold if threshold is not None else None,
            'formula': 'sum(abs(referenceRGB-candidateRGB) at valid pixels)/(validPixels*3)',
            'candidateProcessing': 'none; no resize, blur, registration, or artifact modification',
            'boundary': 'Numeric UI metric only. Image geometry, generated content, clear typography and interactions require separate evidence.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract', required=True)
    parser.add_argument('--contract-sha256', required=True)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--output')
    args = parser.parse_args()
    result = measure(args.contract, args.contract_sha256, args.candidate)
    output = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        path = Path(args.output).resolve()
        inputs = {Path(args.contract).resolve(), Path(args.candidate).resolve()}
        contract = json.loads(Path(args.contract).read_text())
        inputs.add((Path(args.contract).resolve().parent / contract['reference']['path']).resolve())
        if 'mask' in contract:
            inputs.add((Path(args.contract).resolve().parent / contract['mask']['path']).resolve())
        if path in inputs:
            raise ValueError('Refusing to overwrite a measurement input')
        path.write_text(output, encoding='utf-8')
    print(output, end='')


if __name__ == '__main__':
    main()
