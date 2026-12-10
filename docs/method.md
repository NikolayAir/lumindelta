# Recording an SDR measurement session

## Stimulus and scale

Use full-range 8-bit neutral RGB stimuli through a documented SDR signal path. Each permitted code represents equal red, green and blue values. The recorded code describes the planned stimulus. Record the signal path, patch position, area, background and timing to describe how the stimulus reached the display. The CIE 1931 2° standard observer specifies the colour-matching functions. Record the meter's geometry separately. [CIE 1931 observer data](https://cie.co.at/datatable/cie-1931-colour-matching-functions-2-degree-observer) [ArgyllCMS patch presentation options](https://www.argyllcms.com/doc/dispread.html)

Record absolute emission XYZ on a scale where Y expresses luminance in cd/m². The loader validates the declared scale, observer and stimulus. It preserves the supplied values. For example, an Argyll CTI3 export can contain XYZ normalised to white Y = 100. Check the export metadata for the measured absolute white Y before converting such values and record the conversion and original export in the session provenance. [CIE 1931 XYZ colourimetric system](https://www.cie.co.at/eilvterm/17-23-045) [ArgyllCMS CTI3 format](https://www.argyllcms.com/doc/ti3_format.html)

## Acquisition context and source records

Record the display, instrument, correction or calibration identifier, geometry and acquisition settings. A brightness setting records the control and its scale. Use `null` for unknown context. Preserve each repeated reading, its acquisition order and its source reference. Declare a stimulus even when no reading was obtained if it was part of the planned acquisition. That definition keeps an unmeasured patch distinguishable from a recorded zero. [Session format](formats.md)

The bundled example uses invented XYZ readings and synthetic acquisition metadata to demonstrate the loader. Conclusions about instrument accuracy, measurement uncertainty and display behaviour require evidence from acquisition.
